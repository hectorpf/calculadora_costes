"""Regresiones de gestión; todos los archivos se crean en directorios temporales."""

import copy
import hashlib
import json
import tempfile
import unittest
import sqlite3
from unittest.mock import patch
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from calculadora_costes.business import BusinessStore, euros, month_start, next_month
from calculadora_costes.calculator import calculate_budget
from calculadora_costes.catalog import load_catalog
from calculadora_costes.finance import monthly_report
from calculadora_costes.invoice import (InvoiceStore, company_config, invoice_folder,
    invoice_from_budget, invoice_totals, render_invoice)
from calculadora_costes.models import BudgetLine
from calculadora_costes.storage import BudgetStore, write_json

ROOT = Path(__file__).resolve().parents[1]


class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.store = InvoiceStore(self.directory, ROOT)
        self.business = self.store.business
        self.today = date.today()
        self.current = month_start(self.today)
        self.previous = date(self.current.year-(self.current.month == 1), (self.current.month-2) % 12+1, 1)
        product = load_catalog(ROOT / "data/productos_sinteticos.xlsx")[0]
        self.budget = BudgetStore(self.directory).save(customer="Editorial Sintética", title="Ejemplo",
            lines=[BudgetLine(product, 4000)], benefit_percent=Decimal(10), mode="markup")

    def tearDown(self):
        self.temp.cleanup()

    def invoice(self, number="DEMO-QA-0001", *, issued=None, price="100", advance="0", advance_date=None, cost="40"):
        value = invoice_from_budget(self.budget, company_config(ROOT), number)
        value.update(date=(issued or self.current).isoformat(), due_date=(self.today+timedelta(days=60)).isoformat(),
                     advances=advance, production_cost=cost,
                     customer={"name": "Editorial Sintética", "nif": "DEMO-CIF-001", "address": "Calle de ejemplo, 1\n28000 Madrid", "code": "QA01"},
                     lines=[{"kind": "service", "code": "EN001", "description": "Encuadernación sintética", "quantity": "1", "unit_price": price, "vat": "21"}])
        if advance_date:
            value["advance_date"] = advance_date
        return value

    def save(self, value):
        data, _ = render_invoice(value, ROOT)
        path = self.store.save_final(value, data)
        return self.store.read_final(path.with_suffix(".json"))

    def test_unlimited_markup_and_margin_boundary(self):
        lines = [BudgetLine(load_catalog(ROOT / "data/productos_sinteticos.xlsx")[0], 4000)]
        totals = calculate_budget(lines, Decimal(300), "markup")
        self.assertEqual(totals.base_cost, Decimal("7495"))
        self.assertEqual(totals.benefit_amount, Decimal("22485"))
        self.assertEqual(totals.final_price, Decimal("29980"))
        with self.assertRaises(ValueError):
            calculate_budget(lines, Decimal(300), "margin")

    def test_contacts_reused_and_archived_not_deleted(self):
        contact = self.business.save_contact({"name": "Editorial Demo", "nif": "DEMO01", "payment_days": 90})
        again = BusinessStore(self.directory).contact(contact["id"])
        self.assertEqual(again["payment_days"], 90)
        with self.assertRaises(ValueError):
            self.business.save_contact({"name": "Duplicado", "nif": "demo01"})
        again.update(active=False, payment_days=120)
        self.business.save_contact(again, contact["id"])
        self.assertFalse(self.business.contacts(active_only=True))
        self.assertEqual(self.business.contact(contact["id"])["payment_days"], 120)

    def test_versions_preserve_original_and_cash_count_only_current(self):
        original = self.save(self.invoice())
        original_pdf = self.store.pdf_path(original).read_bytes()
        self.business.save_receipt(original["_document_id"], "60", self.today.isoformat())
        edit = self.store.edit_invoice(original)
        edit["lines"][0]["unit_price"] = "200"
        revised = self.save(edit)
        self.assertEqual(revised["_revision"], 2)
        self.assertEqual(self.store.pdf_path(original).read_bytes(), original_pdf)
        records, errors = self.store.list_records()
        self.assertFalse(errors)
        self.assertEqual(len(records), 1)
        state = self.business.payment_state(records[0])
        self.assertEqual(state["collected"], Decimal(60))
        self.assertEqual(state["outstanding"], Decimal(182))
        self.assertEqual(len(self.store.versions(records[0])), 2)
        with self.assertRaises(ValueError):
            self.save(edit)
        copied = self.save(self.store.duplicate_invoice(records[0]))
        self.assertNotEqual(copied["_document_id"], original["_document_id"])
        self.assertEqual(len(self.store.list_records()[0]), 2)
        self.assertEqual(self.business.payment_state(copied)["collected"], 0)

    def test_reduction_below_collected_and_number_change_are_rejected(self):
        original = self.save(self.invoice())
        self.business.save_receipt(original["_document_id"], "100", self.today.isoformat())
        edit = self.store.edit_invoice(original)
        edit["lines"][0]["unit_price"] = "50"
        with self.assertRaises(ValueError):
            self.save(edit)
        self.assertEqual(len(self.store.versions(original)), 1)
        edit["number"] = "DEMO-CHANGED"
        with self.assertRaises(ValueError):
            render_invoice(edit, ROOT)

    def test_drafts_for_revisions_separate_from_new_invoice(self):
        pending = self.invoice("DEMO-QA-DRAFT")
        self.store.save_draft(pending)
        original = self.save(self.invoice())
        self.assertEqual(self.store.load_draft(self.budget["id"])["number"], pending["number"])
        self.store.save_draft(pending)
        edit = self.store.edit_invoice(original)
        edit["lines"][0]["description"] = "Texto corregido"
        self.store.save_draft(edit)
        self.assertEqual(self.store.load_draft(original["_document_id"])["lines"][0]["description"], "Texto corregido")
        self.assertEqual(self.store.load_draft(self.budget["id"])["number"], "DEMO-QA-DRAFT")
        self.save(edit)
        self.assertIsNone(self.store.load_draft(original["_document_id"]))
        self.assertIsNotNone(self.store.load_draft(self.budget["id"]))

    def test_two_editors_never_overwrite_delete_or_publish_a_stale_draft(self):
        invoice = self.invoice()
        other = InvoiceStore(self.directory, ROOT)
        key = self.budget["id"]
        second = copy.deepcopy(invoice)
        self.store.save_draft(invoice)
        with self.assertRaisesRegex(ValueError, "otra ventana"):
            other.save_draft(second)
        second = other.load_draft(key)
        invoice["lines"][0]["description"] = "La edición más reciente"
        self.store.save_draft(invoice)
        second["lines"][0]["description"] = "Texto de la ventana antigua"
        with self.assertRaisesRegex(ValueError, "otra ventana"):
            other.save_draft(second)
        with self.assertRaisesRegex(ValueError, "otra ventana"):
            other.discard_draft(key, second["_draft_stamp"])
        with self.assertRaisesRegex(ValueError, "otra ventana"):
            self.save(second)
        self.assertEqual(self.store.list_records(), ([], []))
        self.assertEqual(other.load_draft(key)["lines"][0]["description"], "La edición más reciente")
        saved = self.save(invoice)
        self.assertNotIn("_draft_stamp", saved)
        self.assertIsNone(self.store.load_draft(key))
        with self.assertRaisesRegex(ValueError, "otra ventana"):
            other.save_draft(second)

    def test_correcting_an_older_invoice_cannot_leave_a_stale_draft(self):
        original = self.save(self.invoice())
        edit = self.store.edit_invoice(original)
        other = self.store.edit_invoice(original)
        self.save(edit)
        with self.assertRaisesRegex(ValueError, "ha cambiado"):
            self.store.save_draft(other)

    def test_cash_partial_correct_remove_and_future_reject(self):
        invoice = self.save(self.invoice())
        entry = self.business.save_receipt(invoice["_document_id"], "60", self.today.isoformat(), "Parcial")
        self.assertEqual(self.business.payment_state(invoice)["status"], "Parcial")
        self.business.save_receipt(invoice["_document_id"], "121", self.today.isoformat(), receipt_id=entry)
        self.assertEqual(self.business.payment_state(invoice)["status"], "Pagada")
        with self.assertRaises(ValueError):
            self.business.save_receipt(invoice["_document_id"], "1", self.today.isoformat())
        self.business.remove_receipt(entry)
        self.assertEqual(self.business.payment_state(invoice)["outstanding"], Decimal(121))
        with self.assertRaises(ValueError):
            self.business.save_receipt(invoice["_document_id"], "1", (self.today+timedelta(days=1)).isoformat())

    def test_advance_requires_date_and_is_cash_once(self):
        value = self.invoice(advance="20")
        with self.assertRaises(ValueError):
            self.save(value)
        value["advance_date"] = self.today.isoformat()
        invoice = self.save(value)
        self.business.save_receipt(invoice["_document_id"], "101", self.today.isoformat())
        report = monthly_report(self.store, self.current)
        self.assertEqual(report["cash"], Decimal(121))
        self.assertEqual(report["outstanding"], 0)
        duplicate = self.store.duplicate_invoice(invoice)
        self.assertEqual(duplicate["advances"], "0.00")
        self.assertNotIn("advance_date", duplicate)

    def test_legacy_import_undated_advance_and_budget_cost_lookup(self):
        value = self.invoice(advance="20", cost=None)
        value.pop("production_cost")
        value.pop("contact_id", None)
        data, _ = render_invoice(value, ROOT)
        root = self.directory / "facturas" / invoice_folder(value["number"])
        root.mkdir(parents=True)
        (root / "factura.pdf").write_bytes(data)
        value.update(created_at=datetime.now().astimezone().isoformat(), pdf_sha256=hashlib.sha256(data).hexdigest())
        write_json(root / "factura.json", value)
        imported = self.store.list_records()[0][0]
        report = monthly_report(self.store, self.current)
        self.assertEqual(report["outstanding"], Decimal(101))
        self.assertEqual(report["cash"], 0)
        self.assertEqual(report["undated_advances"], Decimal(20))
        self.assertFalse(report["missing_costs"])
        advance = self.business.receipts(imported["_document_id"])[0]
        self.business.save_receipt(imported["_document_id"], "20", self.today.isoformat(), receipt_id=advance["id"])
        self.assertEqual(monthly_report(self.store, self.current)["cash"], Decimal(20))
        self.assertIsNotNone(self.store.edit_invoice(imported)["advance_date"])

    def test_corrupt_document_excluded_and_preserved(self):
        invoice = self.save(self.invoice())
        path = self.store.pdf_path(invoice)
        path.write_bytes(b"damaged")
        records, errors = self.store.list_records()
        self.assertFalse(records)
        self.assertEqual(len(errors), 1)
        self.assertEqual(path.read_bytes(), b"damaged")
        self.assertEqual(monthly_report(self.store, self.current)["sales"], 0)

    def test_month_ytd_cash_differs_from_issue_date_and_debt_is_stock(self):
        invoice = self.save(self.invoice(issued=self.previous))
        self.business.save_receipt(invoice["_document_id"], "60", self.today.isoformat())
        past = monthly_report(self.store, self.previous)
        current = monthly_report(self.store, self.current)
        self.assertEqual(past["sales"], Decimal(100))
        self.assertEqual(past["cash"], 0)
        self.assertEqual(past["outstanding"], Decimal(121))
        self.assertEqual(current["sales"], 0)
        self.assertEqual(current["cash"], Decimal(60))
        self.assertEqual(current["outstanding"], Decimal(61))
        if self.current.month > 1:
            self.assertEqual(monthly_report(self.store, self.current, ytd=True)["sales"], Decimal(100))
            self.assertEqual(monthly_report(self.store, self.current, ytd=True)["outstanding"], Decimal(61))

    def test_aging_and_120_day_terms(self):
        past = self.invoice("DEMO-OVERDUE")
        past["due_date"] = (self.today-timedelta(days=61)).isoformat()
        self.save(past)
        for days in (60, 90, 120):
            value = self.invoice(f"DEMO-TERM-{days}")
            value["due_date"] = (self.today+timedelta(days=days)).isoformat()
            self.save(value)
        report = monthly_report(self.store, self.current)
        self.assertEqual(report["aging"]["61–90 días"], Decimal(121))
        self.assertEqual(report["forecast"]["31–60 días"], Decimal(121))
        self.assertEqual(report["forecast"]["61–90 días"], Decimal(121))
        self.assertEqual(report["forecast"]["91–120 días"], Decimal(121))
        self.assertEqual(report["overdue"], Decimal(121))
        self.assertEqual(report["customers"][0]["count"], 4)

    def expense(self, *, base="10", vat="0", issued=None):
        return {"description": "Alquiler sintético", "category": "Alquiler", "supplier": "Ejemplo", "base": base,
                "vat": vat, "period": (issued or self.current).isoformat(), "issued_on": (issued or self.current).isoformat(),
                "due_on": self.today.isoformat(), "due_day": 31}

    def test_expense_paid_correct_and_vat_compare(self):
        self.save(self.invoice())
        expense_id = self.business.save_expense(self.expense(base="10", vat="21"))
        payment = self.business.pay_expense(expense_id, "5", self.today.isoformat())
        report = monthly_report(self.store, self.current)
        self.assertEqual(report["expense_base"], Decimal(10))
        self.assertEqual(report["result"], Decimal(50))
        self.assertEqual(report["paid_expenses"], Decimal(5))
        self.assertEqual(report["expense_debt"], Decimal("7.10"))
        self.business.pay_expense(expense_id, "12.10", self.today.isoformat(), payment_id=payment)
        self.assertEqual(monthly_report(self.store, self.current)["expense_debt"], 0)
        with self.assertRaises(ValueError):
            self.business.save_expense(self.expense(base="5"), expense_id)
        with self.assertRaises(ValueError):
            self.business.archive_expense(expense_id)
        self.business.remove_expense_payment(payment)
        self.business.archive_expense(expense_id)
        self.assertFalse(self.business.expenses())

    def test_monthly_repeat_change_preserves_paid_past_and_no_duplicates(self):
        template = self.business.add_monthly_expense(self.expense(), self.previous)
        self.business.materialize_expenses(next_month(self.current))
        self.business.materialize_expenses(next_month(self.current))
        self.assertEqual(len(self.business.expenses()), 3)
        previous = next(r for r in self.business.expenses() if r["period"] == self.previous.isoformat()[:7])
        self.business.pay_expense(previous["id"], "10", self.previous.isoformat())
        new_template = self.business.change_monthly_expense(template, self.expense(base="20"), self.current)
        self.business.materialize_expenses(next_month(self.current))
        rows = self.business.expenses()
        self.assertEqual(len(rows), 3)
        self.assertEqual(next(r for r in rows if r["id"] == previous["id"])["paid"], 1000)
        self.assertTrue(all(r["base"] == 2000 for r in rows if r["template_id"] == new_template))
        self.business.stop_monthly_expense(new_template, self.current)
        self.business.materialize_expenses(next_month(next_month(self.current)))
        self.assertEqual(len(self.business.expenses()), 2)
        with self.assertRaises(ValueError):
            self.business.change_monthly_expense(template, self.expense(base="30"), self.previous)

    def test_missing_production_cost_is_explicit(self):
        value = self.invoice(cost=None)
        value.pop("production_cost")
        invoice = self.save(value)
        (self.directory / "presupuestos" / f"{self.budget['id']}.json").unlink()
        report = monthly_report(self.store, self.current)
        self.assertEqual(report["missing_costs"], [invoice["number"]])

    def test_failed_publication_keeps_previous_version(self):
        invoice = self.save(self.invoice())
        with self.assertRaises(OSError):
            self.business.publish_invoice(invoice["_document_id"], 2, "unused", "200", "0", None,
                lambda: (_ for _ in ()).throw(OSError("disk failure")), expected_revision=1)
        self.assertEqual(self.business.document(invoice["_document_id"])["revision"], 1)
        self.assertEqual(len(self.store.list_records()[0]), 1)

    def test_corrected_advance_date_and_note_survive_revision(self):
        invoice = self.save(self.invoice(advance="20", advance_date=self.today.isoformat()))
        advance = self.business.receipts(invoice["_document_id"])[0]
        self.business.save_receipt(invoice["_document_id"], "20", self.previous.isoformat(), "Fecha real corregida", advance["id"])
        edit = self.store.edit_invoice(invoice)
        self.assertEqual(edit["advance_date"], self.previous.isoformat())
        self.save(edit)
        self.assertEqual(self.business.receipts(invoice["_document_id"])[0]["note"], "Fecha real corregida")
        self.assertEqual(monthly_report(self.store, self.previous)["cash"], Decimal(20))
        self.assertEqual(monthly_report(self.store, self.current)["cash"], 0)

    def test_unknown_database_version_is_not_rewritten(self):
        with self.business.connection(write=True) as db:
            db.execute("PRAGMA user_version=2")
        with self.assertRaises(ValueError):
            BusinessStore(self.directory)
        with self.business.connection() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_wrong_active_document_link_does_not_double_count(self):
        first = self.save(self.invoice())
        second = self.save(self.invoice("DEMO-QA-0002", price="200"))
        with self.business.connection(write=True) as db:
            db.execute("UPDATE documents SET relative_path=? WHERE id=?", (second["_document_id"], first["_document_id"]))
        records, errors = self.store.list_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(records[0]["number"], "DEMO-QA-0002")

    def test_missing_original_never_hides_a_valid_revision(self):
        first = self.save(self.invoice())
        latest = self.save(self.store.edit_invoice(first))
        self.store.pdf_path(first).with_suffix(".json").unlink()
        self.assertEqual(self.store.list_records(), ([latest], []))
        self.assertTrue(self.store.archive_warnings)
        self.assertEqual(self.store.versions(latest), [latest])
        self.assertEqual(monthly_report(self.store, self.current)["sales"], Decimal(100))
        self.store.pdf_path(latest).unlink()
        records, errors = self.store.list_records()
        self.assertFalse(records)
        self.assertEqual(len(errors), 1)

    def test_sql_failure_does_not_leave_a_false_revision(self):
        first = self.save(self.invoice())
        with self.business.connection(write=True) as db:
            db.execute("CREATE TRIGGER fallo BEFORE UPDATE ON documents BEGIN SELECT raise(ABORT, 'fallo simulado'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.save(self.store.edit_invoice(first))
        self.assertEqual(self.store.versions(first), [first])
        self.assertFalse((self.store.pdf_path(first).parent / "versiones/v0002").exists())

    def test_interrupted_publication_never_becomes_a_legacy_invoice(self):
        def interrupted(*args, **kwargs):
            args[6]()
            raise sqlite3.OperationalError("fallo al confirmar")
        with patch.object(self.business, "publish_invoice", side_effect=interrupted), self.assertRaises(sqlite3.OperationalError):
            self.save(self.invoice())
        self.assertEqual(self.store.list_records(), ([], []))
        first = self.save(self.invoice())
        root = self.store.pdf_path(first).parent
        (root / ".pendiente").touch()
        with self.business.connection(write=True) as db:
            db.execute("DELETE FROM documents")
        records, errors = self.store.list_records()
        self.assertFalse(records)
        self.assertEqual(len(errors), 1)
        self.assertTrue((root / "factura.pdf").exists())

    def test_nif_separators_and_code_cannot_duplicate_a_contact(self):
        first = self.business.save_contact({"name":"Una", "code":"A123", "nif":"B-123.456.78"})
        for field, value in [("nif","b 12345678"), ("code","a123")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.business.save_contact({"name":"Otra", field:value})
        self.assertEqual(self.business.contact(first["id"])["nif"], "B-123.456.78")


if __name__ == "__main__":
    unittest.main()
