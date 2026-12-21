"""Cruces de identidades y lotes del ERP, siempre sobre carpetas temporales."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from openpyxl import Workbook

from calculadora_costes.business import BusinessStore
from calculadora_costes.client_import import Source, read_source, review, apply_import


class ClientImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = BusinessStore(self.root)
        self.csv = self.root / "clientes.csv"

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, source, mapping=None):
        return review(source, mapping or source.guess(), self.store.contacts())

    def commit(self, source, preview=None, update=False):
        return apply_import(self.store, source, source.guess(), preview or self.plan(source), update=update)

    def test_windows_csv_zeroes_additional_fields_and_backup(self):
        self.csv.write_text('Razón social;C.I.F.;Cód. Cliente;Dirección;CP;Población;Días pago;Teléfono;Ruta\n'
                            '"Encuadernación; Árbol";B-108;0001;Mayor 8;01001;Vitoria;90 días;+34 900 000 000;Norte\n',
                            encoding="cp1252")
        data = read_source(self.csv)
        plan = self.plan(data)
        self.assertEqual(self.store.contacts(), [])
        self.assertEqual(plan[0].status, "Nuevo")
        self.assertEqual(plan[0].values["code"], "0001")
        self.assertEqual(plan[0].values["payment_days"], 90)
        self.assertEqual(plan[0].values["address"], "Mayor 8\n01001 Vitoria")
        self.assertEqual(plan[0].values["extra"], {"Ruta":"Norte"})
        backup = self.commit(data, plan)
        with ZipFile(backup) as z:
            self.assertIsNone(z.testzip())
            z.extract("gestion.sqlite3", self.root / "antes")
        self.assertEqual(BusinessStore(self.root / "antes").contacts(), [])
        self.assertEqual(self.plan(data)[0].status, "Sin cambios")
        with self.assertRaises(ValueError):
            self.commit(data)
        self.assertEqual(len(self.store.contacts()), 1)

    def test_erp_json_and_manual_edits_keep_unmapped_data(self):
        path = self.root / "entrada.json"
        path.write_text(json.dumps({"version":1,"clientes":[
            {"id_erp":"CLI-01", "nombre":"Editora Ñ", "activo":False, "plazo_pago":0, "Delegación":"León"},
            {"id_erp":"CLI-02", "nombre":"Editora Sur","email":"a@example.invalid"}]}), encoding="utf-8")
        data = read_source(path)
        self.commit(data)
        first = next(c for c in self.store.contacts() if not c["active"])
        self.assertEqual(first["erp_id"], "CLI-01")
        self.assertEqual(first["payment_days"], 0)
        first["phone"] = "90000000"
        result = self.store.save_contact(first, first["id"])
        self.assertEqual(result["extra"]["Delegación"], "León")
        self.assertEqual(result["erp_id"], "CLI-01")
        self.assertEqual(len(self.store.contacts(active_only=True)), 1)
        self.assertTrue(all(entry.status=="Sin cambios" for entry in self.plan(data)))

    def test_reject_ambiguous_malformed_or_unsupported_input(self):
        for content in ["Nombre;NIF;NIF\nA;B;C", "Nombre;;Fecha\nA;B;C", "Nombre;NIF\nA;B;C", "Nombre;NIF\n", 'Nombre;NIF\n"Sin cerrar;2']:
            self.csv.write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_source(self.csv)
        for content in ['{"version":1,"clientes":[{"nombre":"A","nombre":"B"}]}',
                        '{"version":2,"clientes":[{"nombre":"A"}]}', '{"version":1,"clientes":[{"n":{"n":"A"}}]}']:
            path = self.root / "erp.json"
            path.write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_source(path)

    def test_excel_recognizes_sheet_padded_codes_and_rejects_formula(self):
        book = Workbook()
        book.active.title = "Instrucciones"
        sheet = book.create_sheet("Clientes")
        sheet.append(["Empresa", "Codcli", "CP", "Población"])
        sheet.append(["Prueba", 7, 8001, "Barcelona"])
        sheet["B2"].number_format = "000000"
        sheet["C2"].number_format = "00000"
        path = self.root / "clientes.xlsx"
        book.save(path)
        data = read_source(path)
        self.assertEqual(data.sheet, "Clientes")
        self.assertEqual(self.plan(data)[0].values["code"], "000007")
        self.assertEqual(self.plan(data)[0].values["address"], "08001 Barcelona")
        sheet["A2"] = "=1+1"
        book.save(path)
        with self.assertRaisesRegex(ValueError, "fórmula"):
            read_source(path)

    def test_manual_mapping_two_destinations_and_utf16(self):
        self.csv.write_text("RSOC\tTXT\tTEL\nPrueba\tZona sur\t930000000", encoding="utf-16")
        data = read_source(self.csv)
        with self.assertRaisesRegex(ValueError, "nombre"):
            self.plan(data)
        with self.assertRaisesRegex(ValueError, "dos columnas"):
            self.plan(data, ["name","name","phone"])
        plan = self.plan(data, ["name","skip","phone"])
        self.assertEqual(plan[0].values["phone"],"930000000")
        self.assertEqual(plan[0].values["extra"],{})

    def test_disagreeing_identifiers_and_repeated_values_never_silently_merge(self):
        self.store.save_contact({"name":"A","code":"0001","nif":"B111"})
        self.store.save_contact({"name":"B","code":"0002","nif":"B222"})
        rows = [["A","0001","B-222"],["C","0003","B-333"],["D","0004","B333"],
                ["E","0005","B-111"],["B","",""],["","0006","B666"],["Única","0007","B777"]]
        data = Source(["Cliente","Código","CIF"], list(enumerate(rows,2)))
        self.assertEqual([e.status for e in self.plan(data)], ["Revisar"]*6 + ["Nuevo"])
        self.commit(data, update=True)
        self.assertEqual(len(self.store.contacts()),3)

    def test_updates_are_explicit_and_never_erase_empty_fields(self):
        contact = self.store.save_contact({"name":"Faro","nif":"X-1","email":"a@example.invalid","payment_days":120,"active":False})
        data = Source(["Nombre","NIF","Correo","Teléfono"], [(2, ["Faro","X-1","","912345678"]),(3, ["Nueva","X-2","",""])])
        self.assertEqual([e.status for e in self.plan(data)], ["Cambio","Nuevo"])
        self.commit(data)
        self.assertFalse(self.store.contact(contact["id"])["phone"])
        self.commit(data, update=True)
        changed = self.store.contact(contact["id"])
        for key in ("email","payment_days","active"):
            self.assertEqual(changed[key],contact[key])
        self.assertEqual(changed["phone"],"912345678")

    def test_snapshot_rechecked_and_database_failure_rolls_back_whole_batch(self):
        data = Source(["Nombre","NIF"],[(2,["Uno","B1"]),(3,["Dos","B2"])])
        before = self.plan(data)
        self.store.save_contact({"name":"Dos","nif":"B2"})
        with self.assertRaisesRegex(ValueError,"cambiado"):
            self.commit(data,before)
        self.assertEqual(len(self.store.contacts()),1)
        other = Source(["Nombre","NIF"],[(2,["Uno","B1"]),(3,["Tres","B3"])])
        with self.store.connection(write=True) as db:
            db.execute("CREATE TRIGGER error BEFORE INSERT ON contacts WHEN NEW.name='Tres' BEGIN SELECT raise(ABORT,'fallo'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.commit(other)
        self.assertEqual([c["name"] for c in self.store.contacts()],["Dos"])
        with patch("calculadora_costes.client_import.create_backup", side_effect=OSError("sin espacio")), self.assertRaises(OSError):
            self.commit(other)
        self.assertEqual(len(self.store.contacts()),1)

    def test_ebp_three_files_and_mcp_batch_match_and_can_be_repeated(self):
        examples = Path(__file__).resolve().parents[1] / "docs"
        data = read_source(examples / "ejemplo-ebp" / "Clientes.csv")
        for label in ("Direcciones", "Contactos"):
            data.related[label] = read_source(examples / "ejemplo-ebp" / f"{label}.csv")
        batch = read_source(examples / "ejemplo_clientes_erp.json")
        self.assertTrue(data.from_ebp)
        self.assertEqual(self.plan(data), self.plan(batch))
        self.commit(data)
        self.assertEqual([x.status for x in self.plan(batch)], ["Sin cambios", "Sin cambios"])
        self.assertEqual(len(self.store.contacts()), 2)
        active, = self.store.contacts(active_only=True)
        self.assertEqual(active["code"], "00017")
        self.assertEqual(active["address"], "Calle de Ejemplo, 8\n08001 Barcelona")
        self.assertIn("Muelle de pruebas", active["extra"]["EBP · Direcciones · 1"])
        self.assertIn("almacen@example.invalid", active["extra"]["EBP · Contactos · 2"])
        self.assertEqual(active["payment_days"], 30)

    def test_ebp_active_state_is_not_a_boolean_flag(self):
        data = Source(["Id", "Name", "ThirdType", "ActiveState"],
                      [(n+2, [str(n), f"Nombre {n}", "1", str(n)]) for n in range(6)])
        entries = self.plan(data)
        self.assertEqual([e.values["active"] for e in entries[:5]], [True, False, False, False, False])
        self.assertEqual(entries[5].status, "Revisar")
        generic = Source(["Nombre", "Activo"], [(2, ["A", "0"])])
        self.assertFalse(self.plan(generic)[0].values["active"])
        for kind in ("2", "0", "Supplier", "Prospect", "-1"):
            data.rows = [(2, ["001", "Prueba", kind, "0"])]
            self.assertEqual(self.plan(data)[0].status, "Revisar")
        data = Source(["Name", "ActiveState", "IsBlocked", "IsDeleted"],
                      [(2, ["Uno", "0", "1", "0"]), (3, ["Dos", "0", "0", "1"])])
        self.assertFalse(self.plan(data)[0].values["active"])
        self.assertEqual(self.plan(data)[1].status, "Revisar")

    def test_ebp_blank_state_is_not_assumed_and_invoicing_address_wins(self):
        data = Source(["Id", "Name", "Dirección", "MainInvoicingAddress.Address1", "ActiveState", "ThirdType"],
                      [(2, ["001", "Faro", "Almacén", "Oficina", "0", "1"]),
                       (3, ["002", "Faro Sur", "Casa", "Taller", "", "1"]),
                       (4, ["003", "Olmo", "Local", "Nave", "0", ""])])
        first, no_state, no_kind = self.plan(data)
        self.assertEqual(first.values["address"], "Oficina")
        self.assertEqual(first.values["extra"]["Dirección"], "Almacén")
        self.assertEqual([no_state.status, no_kind.status], ["Revisar", "Revisar"])
        self.commit(data)
        self.assertEqual(len(self.store.contacts()), 1)

    def test_ebp_reordering_an_annex_is_not_an_update_and_partial_lists_do_not_overwrite(self):
        data = read_source(Path(__file__).resolve().parents[1] / "docs" / "ejemplo_clientes_erp.json")
        self.commit(data)
        people = data.related["Contactos"].rows
        people.reverse()
        self.assertEqual(self.plan(data)[0].status, "Sin cambios")
        people.pop()
        self.assertEqual(self.plan(data)[0].status, "Revisar")
        with self.assertRaisesRegex(ValueError, "No hay fichas"):
            self.commit(data, update=True)
        saved, = self.store.contacts(active_only=True)
        self.assertIn("Ana", saved["extra"]["EBP · Contactos · 1"])
        self.assertIn("José", saved["extra"]["EBP · Contactos · 2"])

    def test_ebp_orphan_and_ambiguous_contact_are_rejected_before_save(self):
        master = Source(["Código", "Nombre"], [(2, ["00017", "Taller"])])
        related = Source(["CustomerId", "Nombre"], [(2, ["17", "Taller"])])
        master.related["Contactos"] = related
        with self.assertRaisesRegex(ValueError, "fila 2"):
            self.plan(master)
        related.rows[0][1][0] = "00017"
        master.rows.append((3, ["00017", "Duplicado"]))
        with self.assertRaisesRegex(ValueError, "repetido"):
            self.plan(master)
        related.headers = ["Código cliente", "ThirdId"]
        with self.assertRaisesRegex(ValueError, "una sola columna"):
            self.plan(master)
        self.assertEqual(self.store.contacts(), [])

    def test_unrecognized_ebp_state_and_incomplete_address_never_replace_a_client(self):
        s = Source(["Id", "Name", "Estado", "Dirección (facturación)", "C.P. (facturación)"],
                   [(2, ["01", "Taller", "0", "Mayor 5", "08001"])])
        mapping = s.guess(True)
        self.assertEqual(self.plan(s, mapping)[0].status, "Revisar")
        s.rows[0][1][2] = "Activo"
        self.assertEqual(self.plan(s, mapping)[0].status, "Nuevo")
        self.store.save_contact({"name":"Taller", "code":"01", "address":"Mayor 5\n08001 Barcelona"})
        s.rows[0][1][3] = ""
        self.assertEqual(self.plan(s, mapping)[0].status, "Revisar")

    def test_bad_values_are_row_errors(self):
        data = Source(["Cliente","Días pago","Activo","Email"], [(2,["B","731","Sí",""]),
                      (3,["C","a 60","Sí",""]), (4,["D","90","Baja",""]), (5,["E","90","Sí","sin-arroba"])])
        self.assertTrue(all(e.status == "Revisar" for e in self.plan(data)))
        self.assertFalse(self.store.contacts())


if __name__ == "__main__":
    unittest.main()
