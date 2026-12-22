"""Regresiones de los recorridos cotidianos; datos aislados y sin visores externos."""
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication

from calculadora_costes.finance import customer_key
from calculadora_costes.invoice import company_config, invoice_from_budget, render_invoice
from calculadora_costes.invoice_ui import InvoiceDialog, InvoiceFieldsDialog
from calculadora_costes.management_ui import ExpenseDialog, InvoiceDetailsDialog, PaymentsDialog, TrendChart
from calculadora_costes.ui import CostCalculatorWindow

ROOT = Path(__file__).resolve().parents[1]
APP = QApplication.instance() or QApplication([])


class ManagementUITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.window = CostCalculatorWindow(project_root=ROOT, storage_dir=Path(self.temp.name))
        self.window.load_example()
        self.window.customer.setText("Editorial de prueba con nombre completo")
        self.window.save_button.click()
        self.today = date.today()
        self.month = self.today.replace(day=1)
        self.previous = (self.month-timedelta(days=1)).replace(day=1)

    def tearDown(self):
        for widget in APP.topLevelWidgets():
            if widget is not self.window and widget.parent() is not None:
                widget.hide()
                widget.deleteLater()
        self.window.lines = []
        self.window.close()
        self.window.deleteLater()
        APP.processEvents()
        self.temp.cleanup()

    def invoice(self, *, issued=None, due=None, number="DEMO-TEST-0001"):
        value = invoice_from_budget(self.window.saved_record, company_config(ROOT), number)
        value.update(date=(issued or self.month).isoformat(), due_date=(due or self.today+timedelta(days=30)).isoformat(),
                     customer={"name":"Editorial de prueba con nombre completo", "nif":"DEMO-PRUEBA", "address":"Calle de prueba 1", "code":"T1"},
                     lines=[{"kind":"service", "code":"T", "description":"Trabajo de prueba", "quantity":"1", "unit_price":"100", "vat":"21"}])
        data, _ = render_invoice(value, ROOT)
        path = self.window.invoice_store.save_final(value, data)
        return self.window.invoice_store.read_final(path.with_suffix(".json"))

    def test_partial_save_is_single_and_complete_save_is_explicit(self):
        invoice = self.invoice()
        dialog = PaymentsDialog(self.window.invoice_store, self.window, invoice=invoice)
        self.assertEqual(dialog.amount.text(), "121,00")
        dialog.amount.setText("20,00")
        dialog.save_button.click()
        dialog.save_entry()  # A queued second activation must not collect the remaining balance.
        self.assertEqual(len(dialog.entries), 1)
        self.assertEqual(dialog.outstanding, Decimal("101"))
        self.assertIn("20,00", dialog.message.text())
        self.assertIn("101,00", dialog.message.text())
        self.assertFalse(dialog.save_button.isEnabled())
        self.assertEqual(dialog.amount.text(), "20,00")
        dialog.new_entry()
        self.assertEqual(dialog.amount.text(), "101,00")
        dialog.save_button.click()
        self.assertEqual(dialog.outstanding, 0)
        self.assertFalse(dialog.save_button.isEnabled())
        self.assertEqual(len(dialog.entries), 2)

    def test_remove_requires_confirmation_and_updates_balance(self):
        invoice = self.invoice()
        self.window.business.save_receipt(invoice["_document_id"], "20", self.today.isoformat())
        dialog = PaymentsDialog(self.window.invoice_store, self.window, invoice=invoice)
        dialog.table.selectRow(0)
        with patch("calculadora_costes.management_ui.confirm_removal", return_value=False) as confirmation:
            dialog.remove_entry()
        self.assertEqual(len(dialog.entries), 1)
        self.assertIn("20,00", confirmation.call_args.args[1])
        with patch("calculadora_costes.management_ui.confirm_removal", return_value=True):
            dialog.remove_entry()
        self.assertEqual(dialog.outstanding, Decimal("121"))
        self.assertEqual(len(dialog.entries), 0)

    def test_historical_customer_detail_preserves_cutoff_and_later_receipt(self):
        invoice = self.invoice(issued=self.previous, due=self.month-timedelta(days=1))
        self.window.business.save_receipt(invoice["_document_id"], "121", self.today.isoformat())
        dashboard = self.window.dashboard_page
        dashboard.period_mode.setCurrentIndex(1)
        dashboard.year.setValue(self.previous.year)
        dashboard.month.setCurrentIndex(self.previous.month-1)
        self.assertEqual(dashboard.report["outstanding"], Decimal("121"))
        dashboard.debts.selectRow(0)
        dashboard.open_customer()
        page = self.window.invoices_page
        self.assertEqual(page.table.rowCount(), 1)
        self.assertEqual(page.shown[0]["outstanding"], Decimal("121"))
        self.assertEqual(page.as_of, self.month-timedelta(days=1))
        detail = InvoiceDetailsDialog(self.window.invoice_store, invoice, self.window, as_of=page.as_of)
        self.assertIn("Posterior", detail.receipts.item(0, 2).text())
        page.reset_filters()
        self.assertEqual(page.table.rowCount(), 0)
        self.window.show_page("dashboard")
        self.assertEqual(dashboard.selected_month(), self.previous)

    def test_filters_clear_and_pending_sorted_by_due_date(self):
        later = self.invoice(number="DEMO-TEST-0002", due=self.today+timedelta(days=90))
        earlier = self.invoice(number="DEMO-TEST-0001", due=self.today-timedelta(days=2))
        page = self.window.invoices_page
        page.refresh()
        self.assertEqual(page.shown[0]["invoice"]["_document_id"], earlier["_document_id"])
        self.assertEqual(page.table.rowCount(), 2)
        page.search.setText("missing")
        self.assertEqual(page.table.rowCount(), 0)
        page.reset_filters()
        self.assertEqual(page.table.rowCount(), 2)
        self.assertIn("de", page.period.itemText(1))
        page.set_status("Vencida")
        self.assertEqual(page.table.rowCount(), 1)
        self.assertEqual(len(page.actions), 3)

    def test_read_only_double_click_does_not_open_editor(self):
        self.invoice()
        page = self.window.invoices_page
        page.refresh()
        with patch("calculadora_costes.management_ui.InvoiceDetailsDialog") as viewer, patch.object(page, "run_editor") as editor:
            page.table.doubleClicked.emit(page.table.model().index(0, 0))
            self.assertTrue(viewer.called)
            editor.assert_not_called()

    def test_cash_detail_can_open_invoice_issued_after_cutoff(self):
        invoice = self.invoice(issued=self.month)
        self.window.business.save_receipt(invoice["_document_id"], "20", self.previous.isoformat())
        dashboard = self.window.dashboard_page
        dashboard.period_mode.setCurrentIndex(1)
        dashboard.year.setValue(self.previous.year)
        dashboard.month.setCurrentIndex(self.previous.month-1)
        self.assertEqual(dashboard.report["cash"], Decimal("20"))
        dashboard.open_document(invoice["_document_id"])
        self.assertEqual(self.window.invoices_page.table.rowCount(), 1)
        self.assertEqual(self.window.invoices_page.selected()["date"], self.month.isoformat())

    def test_year_expenses_match_metric_and_historical_payments(self):
        # Two months in a completed year also exercise January on the host clock.
        year = self.today.year-1
        business = self.window.business
        for month, amount in ((1, "100"), (2, "200")):
            business.save_expense({"description":f"Mes {month}", "category":"Otros", "base":amount, "vat":"0",
                "period":f"{year}-{month:02}-01", "issued_on":f"{year}-{month:02}-01", "due_on":f"{year}-{month:02}-28"})
        expense = business.expenses()[0]
        business.pay_expense(expense["id"], "10", self.today.isoformat())
        dashboard = self.window.dashboard_page
        dashboard.period_mode.setCurrentIndex(2)
        dashboard.year.setValue(year)
        dashboard.month.setCurrentIndex(1)
        self.assertEqual(dashboard.expense_table.rowCount(), 2)
        self.assertEqual(dashboard.report["expense_base"], Decimal("300"))
        self.assertEqual(sum(r["base"] for r in dashboard.expenses_shown), 30000)
        self.assertTrue(all(r["paid_at_cutoff"] == 0 for r in dashboard.expenses_shown))
        dashboard.period_mode.setCurrentIndex(1)
        self.assertEqual(dashboard.expense_table.rowCount(), 1)

    def test_expense_progressive_fields_and_paid_save(self):
        dialog = ExpenseDialog(self.window.invoice_store, self.month, self.window)
        self.assertTrue(dialog.extra_fields.isHidden())
        self.assertTrue(dialog.paid_fields.isHidden())
        dialog.extra_button.setChecked(True)
        self.assertFalse(dialog.extra_fields.isHidden())
        dialog.monthly.setChecked(True)
        self.assertFalse(dialog.repeat_fields.isHidden())
        dialog.monthly.setChecked(False)
        dialog.description.setText("Luz")
        dialog.base.setText("100,00")
        dialog.vat.setCurrentText("21")
        dialog.paid.setChecked(True)
        self.assertFalse(dialog.paid_fields.isHidden())
        dialog.save()
        saved = next(r for r in self.window.business.expenses() if r["id"] == dialog.saved_expense_id)
        self.assertEqual(saved["paid"], 12100)

    def test_plain_invoice_fields_validate_without_losing_data(self):
        invoice = self.invoice()
        editor = InvoiceDialog(self.window.invoice_store.edit_invoice(invoice), self.window.invoice_store, self.window)
        fields = InvoiceFieldsDialog(editor)
        fields.table.item(0, 1).setText("Concepto corregido")
        fields.table.item(0, 2).setText("2")
        fields.table.item(0, 3).setText("50,00")
        fields.apply()
        self.assertEqual(editor.invoice["lines"][0]["description"], "Concepto corregido")
        self.assertEqual(Decimal(editor.invoice["lines"][0]["unit_price"]), Decimal("50"))
        self.assertEqual(editor.invoice["number"], invoice["number"])
        self.assertEqual(editor.invoice["_revision"], invoice["_revision"])
        invalid = InvoiceFieldsDialog(editor)
        invalid.table.item(0, 2).setText("-1")
        invalid.apply()
        self.assertTrue(invalid.message.text())
        self.assertEqual(Decimal(editor.invoice["lines"][0]["quantity"]), Decimal("2"))

    def test_chart_axis_never_repeats_an_amount(self):
        chart = TrendChart()
        for amount in (0, 3, 10, 99, 101, 1234, 55947, 990000):
            chart.set_values([{"month": "2026-01", "sales": Decimal(amount), "expenses": Decimal(0), "future": False}])
            step, ticks = chart._scale()
            self.assertGreaterEqual(step*ticks, amount)
            self.assertLessEqual(ticks, 4)
            self.assertTrue(float(step).is_integer(), (amount, step))


if __name__ == "__main__":
    unittest.main()
