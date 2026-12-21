"""El traslado de datos debe funcionar también al cambiar la carpeta del usuario."""
import shutil
import sqlite3
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

import pymupdf as pdf

from calculadora_costes.backup import create_backup, empty_installation, restore_backup
from calculadora_costes.business import BusinessStore
from calculadora_costes.catalog import load_catalog
from calculadora_costes.client_import import apply_import, read_ebp_folder, review
from calculadora_costes.documents import export_offer
from calculadora_costes.invoice import InvoiceStore, company_config, invoice_from_budget, render_invoice
from calculadora_costes.models import BudgetLine
from calculadora_costes.storage import BudgetStore, write_json

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "productos_sinteticos.xlsx"


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.old = BusinessStore(self.root / "antigua")
        self.new = BusinessStore(self.root / "nueva")
        self.products = load_catalog(SAMPLE)
        self.customer = self.old.save_contact({"name":"Taller de Pruebas", "nif":"DEMO-1",
                                               "address":"Calle de ejemplo, 7", "email":"privado@example.invalid"})

    def budget(self, many=False):
        items = self.products if many else self.products[:1]
        return BudgetStore(self.old.directory).save(
            customer=self.customer["name"], title="Encuadernación de catálogo", contact_id=self.customer["id"],
            lines=[BudgetLine(p, 4000) for p in items], benefit_percent=Decimal(25), mode="markup",
            synthetic=not many)

    def test_customer_pdf_has_only_public_totals(self):
        record = self.budget()
        target = self.old.directory / "ofertas"
        with pdf.open(export_offer(record, ROOT, target)) as doc:
            content = doc[0].get_text().replace("\xa0", " ")
            self.assertIn(record["id"], content)
            self.assertEqual(len(doc), 1)
            for value in ("9.368,75", "Taller de Pruebas", "4.000", "Rústica fresada", "Total sin IVA", "Sin validez comercial"):
                self.assertIn(value, content)
            for private in ("beneficio", "coste", "margen", "7.495", "1.873", "privado@example", "1,85", "095,00"):
                self.assertNotIn(private, content.casefold())

    def test_customer_pdf_continues_across_pages_and_only_totals_once(self):
        record = self.budget(many=True)
        with pdf.open(export_offer(record, ROOT, self.old.directory / "ofertas")) as doc:
            pages = [page.get_text().replace("\xa0", " ") for page in doc]
            self.assertGreater(len(doc), 1)
            for i, page in enumerate(pages, 1):
                self.assertIn(f"{i} de {len(doc)}", page)
                self.assertIn(record["id"], page)
                self.assertNotIn("Sin validez comercial", page)
                self.assertEqual("Total sin IVA" in page, i == len(doc))
            for product in self.products:
                self.assertIn(product.name, "".join(pages).replace("\xad", "-"))

    def test_move_with_catalog_invoices_receipts_expenses_and_offers(self):
        record = self.budget()
        export_offer(record, ROOT, self.old.directory / "ofertas")
        invoice = invoice_from_budget(record, company_config(ROOT), "DEMO-TRASLADO")
        invoice.update(customer={k:self.customer[k] for k in ("name", "nif", "address", "code")},
                       contact_id=self.customer["id"])
        store = InvoiceStore(self.old.directory, ROOT)
        store.save_final(invoice, render_invoice(invoice, ROOT)[0])
        doc = store.list_records()[0][0]
        self.old.save_receipt(doc["_document_id"], "20", "2022-01-02")
        self.old.save_expense({"category":"Luz", "description":"Prueba", "base":"50", "vat":"21",
                               "issued_on":"2022-01-01", "due_on":"2022-01-02", "period":"2022-01-01"})
        rates = self.root / "Precios.xlsx"
        shutil.copyfile(SAMPLE, rates)
        write_json(self.old.directory / "preferencias.json", {"catalog_path":str(rates)})
        with self.old.connection(write=True):
            backup = create_backup(self.old, self.root / "copias", rates)
        rates.unlink()
        self.assertTrue(empty_installation(self.new))
        self.assertEqual(restore_backup(backup, self.new, ROOT), (1, 1, 1))
        self.assertFalse(empty_installation(self.new))
        self.assertEqual(self.new.contacts(), self.old.contacts())
        self.assertEqual(self.new.receipts(), self.old.receipts())
        self.assertEqual(self.new.expenses(), self.old.expenses())
        self.assertEqual(BudgetStore(self.new.directory).list_records()[0], [record])
        self.assertEqual(InvoiceStore(self.new.directory, ROOT).list_records()[0][0]["number"], "DEMO-TRASLADO")
        self.assertEqual(load_catalog(self.new.directory / "tarifas" / rates.name), self.products)
        self.assertIn("Precios.xlsx", (self.new.directory / "preferencias.json").read_text())
        self.assertEqual(len(list((self.new.directory / "ofertas").glob("*.pdf"))), 1)
        with self.assertRaisesRegex(ValueError, "ya tiene datos"):
            restore_backup(backup, self.new, ROOT)

    def test_corrupt_extra_or_relative_paths_do_not_replace_empty_directory(self):
        for name in ("../afuera.json", "ofertas/../fuera.pdf", "facturas/indebido.exe", "C:/fuera.txt", "gestion.sqlite3"):
            with self.subTest(name=name):
                path = self.root / "copia.zip"
                with ZipFile(path, "w") as archive:
                    archive.writestr(name, "ficticio")
                with self.assertRaises((ValueError, sqlite3.Error)):
                    restore_backup(path, self.new, ROOT)
                self.assertTrue(empty_installation(self.new))
        self.assertFalse((self.root / "afuera.json").exists())
        with self.assertRaises(ValueError):
            create_backup(self.old, self.old.directory / "facturas" / "copias")

    def test_windows_metadata_and_external_lists_do_not_break_a_transfer(self):
        self.budget()
        folder = self.old.directory / "presupuestos"
        for name in ("desktop.ini", "Thumbs.db", "Clientes.csv"):
            (folder / name).write_text("extra", encoding="utf-8")
        with self.old.connection(write=True):
            backup = create_backup(self.old, self.root / "copias", SAMPLE)
        with ZipFile(backup) as z:
            self.assertFalse(any(f.endswith((".ini", ".db", ".csv")) for f in z.namelist()))
        self.assertEqual(restore_backup(backup, self.new, ROOT), (1, 1, 0))

    def test_pre_erp_database_can_import_and_move_without_losing_secondary_contacts(self):
        # La edición anterior aún no conocía los identificadores y anexos de EBP.
        with self.old.connection(write=True) as db:
            db.execute("DROP TABLE contact_sources")
        updated = BusinessStore(self.old.directory)
        self.assertEqual(updated.contact(self.customer["id"]), self.customer)
        source = read_ebp_folder(ROOT / "docs" / "ejemplo-ebp")
        mapping = source.guess()
        entries = review(source, mapping, updated.contacts())
        apply_import(updated, source, mapping, entries, catalog=SAMPLE)
        with updated.connection(write=True):
            backup = create_backup(updated, self.root / "copias", SAMPLE)
        self.assertEqual(restore_backup(backup, self.new, ROOT), (3, 0, 0))
        self.assertEqual(updated.contacts(), self.new.contacts())
        self.assertEqual([e.status for e in review(source, mapping, self.new.contacts())],
                         ["Sin cambios", "Sin cambios"])
