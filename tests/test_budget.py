import json
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from calculadora_costes.calculator import calculate_budget, parse_quantity
from calculadora_costes.catalog import load_catalog
from calculadora_costes.documents import export_budget
from calculadora_costes.models import BudgetLine, Product
from calculadora_costes.storage import BudgetStore, lines_from_record, write_json

ROOT = Path(__file__).resolve().parents[1]
D = Decimal


def product(code="A", fixed="10", unit="1"):
    return Product(code, "Servicio sintético", "Encuadernación", "libro", D(fixed), D(unit))


class BudgetCalculationTests(unittest.TestCase):
    def test_margin_20_matches_markup_25(self):
        lines = [BudgetLine(product(fixed="0"), 100)]
        markup = calculate_budget(lines, D("25"), "markup")
        margin = calculate_budget(lines, D("20"), "margin")
        self.assertEqual(markup.final_price, D("125.00"))
        self.assertEqual(markup, margin)
        self.assertEqual(margin.benefit_amount, D("25.00"))

    def test_multiple_services_count_each_setup_once(self):
        result = calculate_budget([BudgetLine(product(), 100), BudgetLine(product("B", "5", "0.20"), 100)], D("10"))
        self.assertEqual(result.fixed_total, D("15.00"))
        self.assertEqual(result.variable_total, D("120.00"))
        self.assertEqual(result.final_price, D("148.50"))

    def test_fractional_cent_unit_cost_is_preserved(self):
        result = calculate_budget([BudgetLine(product(fixed="0", unit="0.0045"), 4000)], D("0"))
        self.assertEqual(result.base_cost, D("18.00"))

    def test_invalid_boundaries_are_rejected(self):
        line = BudgetLine(product(), 100)
        for percent, mode in ((D("100"), "margin"), (D("-1"), "markup"), (D("NaN"), "markup")):
            with self.subTest(percent=percent, mode=mode), self.assertRaises(ValueError):
                calculate_budget([line], percent, mode)
        for quantity in (0, -1, True, 1.5):
            with self.subTest(quantity=quantity), self.assertRaises(ValueError):
                calculate_budget([BudgetLine(product(), quantity)], D("0"))

    def test_same_product_cannot_charge_two_setups(self):
        with self.assertRaises(ValueError):
            calculate_budget([BudgetLine(product(), 10), BudgetLine(product(), 15)], D("0"))

    def test_spanish_quantity_input(self):
        self.assertEqual(parse_quantity("4.000"), 4000)
        for text in ("1.5", "1,5", "0", "-2", "4.00"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_quantity(text)


class ExcelCatalogTests(unittest.TestCase):
    def test_actual_workbook_and_cached_example(self):
        products = load_catalog(ROOT / "data" / "productos_sinteticos.xlsx")
        self.assertEqual(len(products), 20)
        self.assertEqual(products[0].name, "Rústica fresada")
        self.assertEqual(products[0].unit_cost, D("1.85"))
        workbook = load_workbook(ROOT / "data" / "productos_sinteticos.xlsx", data_only=True, read_only=True)
        try:
            self.assertEqual(workbook["Guía"]["B20"].value, 9368.75)
        finally:
            workbook.close()

    def test_wrong_extension_rejected(self):
        with self.assertRaises(ValueError):
            load_catalog(ROOT / "data" / "precios.csv")

    def test_invalid_excel_does_not_replace_catalog(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.xlsx"
            path.write_text("No es un Excel", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_catalog(path)

    def test_unrepresentable_amount_points_to_the_field_and_row(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "costes.xlsx"
            for fixed, unit, field in (("1E+30","1","fijo"), ("1","1E+30","unitario")):
                sheet = Workbook().active
                sheet.title = "Productos"
                sheet.append(["Código","Producto","Categoría","Unidad","Coste fijo","Coste unitario","Activo","Notas"])
                sheet.append(["01","Libro","Taller","libro",fixed,unit,"Sí",""])
                sheet.parent.save(path)
                with self.assertRaisesRegex(ValueError, "Fila 2.*coste " + field):
                    load_catalog(path)


class BudgetStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.store = BudgetStore(self.directory)

    def tearDown(self):
        self.temp.cleanup()

    def save(self, customer="Cliente de prueba"):
        return self.store.save(customer=customer, title="Trabajo sintético",
                               lines=[BudgetLine(product(), 100)], benefit_percent=D("25"), mode="markup")

    def test_roundtrip_and_tariff_snapshot(self):
        record = self.save()
        new_tariff = replace(product(), unit_cost=D("9.99"))
        self.assertEqual(new_tariff.unit_cost, D("9.99"))
        records, errors = self.store.list_records()
        self.assertEqual(errors, [])
        self.assertEqual(records, [record])
        self.assertEqual(lines_from_record(records[0])[0].product.unit_cost, D("1"))
        self.assertEqual(records[0]["totals"]["final_price"], "137.50")

    def test_new_save_does_not_overwrite_previous(self):
        a, b = self.save(), self.save()
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(len(list((self.directory / "presupuestos").glob("*.json"))), 2)

    def test_corrupt_amount_is_reported_and_preserved(self):
        record = self.save()
        path = self.directory / "presupuestos" / f"{record['id']}.json"
        record["totals"]["final_price"] = "999"
        write_json(path, record)
        records, errors = self.store.list_records()
        self.assertEqual(records, [])
        self.assertEqual(len(errors), 1)
        self.assertTrue(path.exists())

    def test_failed_atomic_save_preserves_previous_file(self):
        path = self.directory / "preferencias.json"
        write_json(path, {"value": 1})
        with patch("calculadora_costes.storage.os.replace", side_effect=OSError("Disco simulado")):
            with self.assertRaises(OSError):
                write_json(path, {"value": 2})
        self.assertEqual(json.loads(path.read_text()), {"value": 1})
        self.assertEqual([p.name for p in self.directory.iterdir()], ["preferencias.json"])

    def test_invalid_metadata_is_reported_without_breaking_history(self):
        record = self.save()
        path = self.directory / "presupuestos" / f"{record['id']}.json"
        for key, value in (("created_at", None), ("created_at", "fecha incorrecta"), ("customer", True), ("title", "")):
            with self.subTest(key=key, value=value):
                damaged = {**record, key: value}
                write_json(path, damaged)
                records, errors = self.store.list_records()
                self.assertEqual(records, [])
                self.assertEqual(len(errors), 1)
                self.assertTrue(path.exists())

    def test_invalid_service_is_reported_without_breaking_history(self):
        record = self.save()
        path = self.directory / "presupuestos" / f"{record['id']}.json"
        record["lines"][0]["product"]["code"] = None
        write_json(path, record)
        records, errors = self.store.list_records()
        self.assertEqual(records, [])
        self.assertEqual(len(errors), 1)

    def test_summary_escapes_customer_and_keeps_logo(self):
        record = self.save("<script>alert('x')</script>")
        path = export_budget(record, ROOT, self.directory / "resumenes")
        html = path.read_text(encoding="utf-8")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("data:image/png;base64,", html)
        self.assertNotIn("{{", html)
        self.assertIn("137,50 €", html)
