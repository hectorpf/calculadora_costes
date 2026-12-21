"""Recorridos Qt de gestión y capturas de los widgets; nunca escribe muestras en output/."""

import argparse
import hashlib
import json
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pymupdf as pdf
from PySide6.QtCore import QDate, QPoint, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from calculadora_costes.invoice import company_config, invoice_from_budget, invoice_totals, render_invoice
from calculadora_costes.invoice_ui import InvoiceDialog
from calculadora_costes.management_ui import ContactDialog, ExpenseDialog, PaymentsDialog, VersionsDialog, DraftsDialog
from calculadora_costes.storage import write_json
from calculadora_costes.ui import CostCalculatorWindow

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "management-review"
WORK.mkdir(parents=True, exist_ok=True)
application = QApplication.instance() or QApplication([])


def screenshot(widget, name):
    widget.show()
    application.processEvents()
    widget.repaint()
    application.processEvents()
    frame = widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    if not frame.save(str(WORK / name)):
        raise OSError("No se pudo guardar la captura.")


def seed_extras(window, budget):
    """Datos de revisión sintéticos, en la carpeta work elegida expresamente."""
    config = company_config(ROOT)
    today = date.today()
    for index, (name, nif, days, price, partial) in enumerate((
        ("Imprenta Norte · DEMO", "DEMO-NORTE", 120, "3200", "1000"),
        ("Editorial Abierta · DEMO", "DEMO-ABIERTA", 60, "1800", "0"),
        ("Imprenta Norte · DEMO", "DEMO-NORTE", 90, "950", "0"),
    )):
        existing = next((c for c in window.business.contacts() if c["nif"] == nif), None)
        contact = existing or window.business.save_contact({"name": name, "nif": nif, "address": "Calle Sintética, 1\n28000 Madrid", "code": f"C{index+2:03}", "payment_days": days})
        candidate = invoice_from_budget(budget, config, window.invoice_store.suggested_number(config))
        candidate.update(customer={k: contact[k] for k in ("name", "nif", "address", "code")}, contact_id=contact["id"], production_cost=str(Decimal(price)*Decimal("0.65")),
            date=(today-timedelta(days=45 if index == 2 else min(7, today.day-1) if index == 1 else 0)).isoformat(),
            due_date=(today+timedelta(days=days) if index != 2 else today-timedelta(days=15)).isoformat(),
            lines=[{"kind": "service", "code": "EN002", "description": "Trabajo sintético de encuadernación", "quantity": "1", "unit_price": price, "vat": "21"}])
        data, _ = render_invoice(candidate, ROOT)
        path = window.invoice_store.save_final(candidate, data)
        record = window.invoice_store.read_final(path.with_suffix(".json"))
        if Decimal(partial):
            window.business.save_receipt(record["_document_id"], partial, today.isoformat(), "Entrega a cuenta DEMO")
    for category, amount, vat in (("Luz", "220", "21"), ("Agua", "45", "10"), ("Limpieza", "180", "21"), ("Alquiler", "1200", "21")):
        window.business.add_monthly_expense({"description": category+" · mensual DEMO", "category": category, "base": amount, "vat": vat, "due_day": 28}, today.replace(day=1))


def check(directory):
    results = []
    window = CostCalculatorWindow(project_root=ROOT, storage_dir=directory)
    window.show()
    application.processEvents()
    window.load_example()
    window.benefit_percent.setText("300")
    assert window.result.final_price == Decimal("29980.00")
    assert window.metrics["benefit"].text() == "22.485,00 €"
    assert window.metrics["fixed"].parentWidget().property("role") == "expense"
    results.append("Beneficio 300% y costes en rojo sin perder el cálculo")
    dialog = ContactDialog(window.business, window)
    for key, text in {"name": "Editorial del Libro · DEMO", "nif": "DEMO-LIBRO", "code": "C001", "email": "cliente@example.invalid"}.items():
        dialog.fields[key].setText(text)
    dialog.fields["address"].setPlainText("Calle de los Libros, 24\n28000 Madrid")
    dialog.days.setValue(90)
    dialog.save()
    assert dialog.result_contact
    contact = dialog.result_contact
    window.customer.refresh()
    window.customer.setCurrentIndex(window.customer.findData(contact["id"]))
    assert window.customer.text() == contact["name"]
    window.benefit_percent.setText("10")
    window.save_button.click()
    assert window.saved_record["contact_id"] == contact["id"]
    results.append("Ficha de empresa guardada desde Qt y presupuesto vinculado")
    value = invoice_from_budget(window.saved_record, company_config(ROOT), window.invoice_store.suggested_number(company_config(ROOT)))
    editor = InvoiceDialog(value, window.invoice_store, window)
    editor.resize(930, 540)
    editor.show()
    application.processEvents()
    assert editor.canvas.fit_mode == "width"
    assert editor.canvas.horizontalScrollBar().maximum() == 0
    initial_zoom = editor.canvas.zoom
    editor.canvas.fit("page")
    assert editor.canvas.zoom < initial_zoom
    editor.canvas.fit("width")
    for control in (editor.draft_button, editor.generate_button, editor.close_button):
        point = control.mapTo(editor, QPoint())
        assert point.y() >= 0 and point.y()+control.height() <= editor.height()
    editor.customer_combo.setCurrentIndex(editor.customer_combo.findData(contact["id"]))
    editor.select_customer()
    assert editor.invoice["customer"]["nif"] == "DEMO-LIBRO"
    assert editor.invoice["due_date"] == (date.today()+timedelta(days=90)).isoformat()
    editor.change_term(120)
    assert editor.invoice["due_date"] == (date.today()+timedelta(days=120)).isoformat()
    editor.change_term(90)
    editor.canvas.edit_key(("lines", 0, "description"))
    editor.canvas.active[1].setPlainText("Rústica fresada · concepto revisado en la hoja")
    assert editor.canvas.finish_edit()
    editor.draft_button.click()
    assert window.invoice_store.load_draft(window.saved_record["id"])["customer"]["nif"] == "DEMO-LIBRO"
    with patch("calculadora_costes.invoice_ui.QDesktopServices.openUrl", return_value=True):
        editor.generate_button.click()
    assert editor.final_path
    assert editor.final_path.read_bytes() == editor.pdf_bytes
    record = window.invoice_store.list_records()[0][0]
    original_hash = hashlib.sha256(editor.final_path.read_bytes()).hexdigest()
    results.append("Desplegable fiscal, plazos 90/120, edición sobre hoja, borrador y PDF de la vista previa")
    payments = PaymentsDialog(window.invoice_store, window, invoice=record)
    payments.amount.setText("1000")
    payments.save_button.click()
    assert window.business.payment_state(record)["status"] == "Parcial"
    payments.new_button.click()
    payments.save_button.click()
    assert window.business.payment_state(record)["status"] == "Pagada"
    payments.table.selectRow(0)
    payments.edit_entry()
    payments.note.setText("Cobro corregido en Qt")
    payments.save_entry()
    assert any(r["note"] == "Cobro corregido en Qt" for r in window.business.receipts(record["_document_id"]))
    results.append("Cobro parcial, cobro del saldo completo y corrección de movimiento")
    revised = InvoiceDialog(window.invoice_store.edit_invoice(record), window.invoice_store, window)
    revised.canvas.edit_key(("lines", 0, "description"))
    revised.canvas.active[1].setPlainText("Rústica fresada · factura rehecha v2")
    revised.canvas.finish_edit()
    with patch("calculadora_costes.invoice_ui.QDesktopServices.openUrl", return_value=True):
        revised.generate_button.click()
    assert revised.final_path
    active = window.invoice_store.list_records()[0][0]
    assert active["_revision"] == 2 and active["number"] == record["number"]
    assert window.business.payment_state(active)["status"] == "Pagada"
    assert hashlib.sha256(window.invoice_store.pdf_path(record).read_bytes()).hexdigest() == original_hash
    versions = VersionsDialog(window.invoice_store, active, window)
    assert versions.table.rowCount() == 2
    results.append("Rehacer conserva número, PDF anterior, cobros y una única versión contable")
    expense = ExpenseDialog(window.invoice_store, date.today().replace(day=1), window)
    expense.description.setText("Nóminas · DEMO")
    expense.category.setCurrentText("Empleados")
    expense.base.setText("3500")
    expense.paid.setChecked(True)
    expense.save()
    assert expense.saved_expense_id
    assert next(r for r in window.business.expenses() if r["id"] == expense.saved_expense_id)["paid"] == 350000
    results.append("Gasto de empleados creado y pagado desde el formulario Qt")
    seed_extras(window, window.saved_record)
    window.show_page("invoices")
    page = window.invoices_page
    page.set_status("Todos los estados")
    assert page.table.rowCount() == 4
    page.set_status("Pagada")
    assert page.table.rowCount() == 1
    page.set_status("Vencida")
    assert page.table.rowCount() == 1
    page.set_status("Todos los estados")
    page.customer.setCurrentIndex(page.customer.findText("Imprenta Norte · DEMO"))
    assert page.table.rowCount() == 2
    page.customer.setCurrentIndex(0)
    page.search.setText("DEMO-LIBRO")
    assert page.table.rowCount() == 1
    page.search.clear()
    results.append("Facturas globales: filtros por cliente, estado, número y CIF")
    window.show_page("dashboard")
    dashboard = window.dashboard_page
    assert dashboard.report["expense_base"] == Decimal(5145)
    assert dashboard.report["cash"] == Decimal("10975.85")
    assert dashboard.expense_table.rowCount() == 5
    assert dashboard.dues.rowCount() == 3
    assert dashboard.issued.rowCount() == 3 and dashboard.cash.rowCount() == 3
    dashboard.period_mode.setCurrentIndex(2)
    assert dashboard.report["ytd"] and dashboard.evolution.rowCount() == 12
    dashboard.debts.selectRow(0)
    key = dashboard.debts.selected_id()
    dashboard.open_customer()
    assert window.current_page == "invoices" and page.customer.currentData() == key
    results.append("Resumen mensual/anual: cobros, producción, cinco gastos, cartera, vencimientos y detalle por empresa")
    (WORK / "invoice_v2.pdf").write_bytes(revised.final_path.read_bytes())
    with pdf.open(revised.final_path) as document:
        document[0].get_pixmap(matrix=pdf.Matrix(1.3, 1.3), alpha=False).save(WORK / "invoice_v2.png")
    for page_key in ("budget", "invoices", "dashboard", "contacts", "catalog", "history"):
        window.show_page(page_key)
        application.processEvents()
        assert window.pages.currentWidget() is window.views[page_key]
        for control in window.navigation.values():
            p = control.mapTo(window, QPoint())
            assert p.x() >= 0 and p.y()+control.height() <= window.height()
    results.append("Navegación completa accesible en ventana de 1115×628")
    failed_payment = ExpenseDialog(window.invoice_store, date.today().replace(day=1), window)
    failed_payment.show()
    application.processEvents()
    assert failed_payment.height() <= application.primaryScreen().availableGeometry().height()
    failed_payment.description.setText("Comprobación de reintento")
    failed_payment.base.setText("1")
    failed_payment.paid.setChecked(True)
    with patch.object(window.business, "pay_expense", side_effect=OSError("Fallo simulado del pago")):
        failed_payment.save()
    saved = failed_payment.saved_expense_id
    assert saved and failed_payment.message.text()
    failed_payment.save()
    assert failed_payment.saved_expense_id == saved
    assert len([r for r in window.business.expenses() if r["description"] == "Comprobación de reintento"]) == 1
    paid = next(r for r in window.business.expenses() if r["id"] == saved)["payments"][0]
    window.business.remove_expense_payment(paid["id"])
    window.business.archive_expense(saved)
    duplicate_company = ContactDialog(window.business, window)
    duplicate_company.fields["name"].setText("Duplicado")
    duplicate_company.fields["nif"].setText(contact["nif"])
    duplicate_company.save()
    assert duplicate_company.message.text() and not duplicate_company.result_contact
    results.append("Errores de CIF duplicado y reintento de pago sin duplicar el gasto")
    window.lines = []
    window.close()
    write_json(WORK / "qt_results.json", {"checks": len(results), "results": results})
    print(json.dumps({"checks": len(results), "results": results}, ensure_ascii=False))


def capture(directory, page):
    window = CostCalculatorWindow(project_root=ROOT, storage_dir=directory)
    target = window
    if page == "budget":
        window.load_example()
        window.customer.setText("Editorial del Libro · DEMO")
        window.benefit_percent.setText("300")
    elif page in ("editor", "payments", "versions", "expense", "contact", "drafts"):
        record = window.invoice_store.list_records()[0][0]
        if page == "editor":
            target = InvoiceDialog(window.invoice_store.edit_invoice(record), window.invoice_store, window)
        elif page == "payments":
            target = PaymentsDialog(window.invoice_store, window, invoice=record)
        elif page == "versions":
            target = VersionsDialog(window.invoice_store, record, window)
        elif page == "expense":
            target = ExpenseDialog(window.invoice_store, date.today().replace(day=1), window)
        elif page == "drafts":
            target = DraftsDialog(window.invoice_store, window)
        else:
            target = ContactDialog(window.business, window, window.business.contacts()[0])
    else:
        window.show_page("dashboard" if page in ("expenses", "portfolio") else page)
        if page == "expenses":
            window.dashboard_page.tabs.setCurrentIndex(1)
        elif page == "portfolio":
            window.dashboard_page.scroll.verticalScrollBar().setValue(600)
    window.show()
    target.show()
    def finish():
        if page == "portfolio":
            window.dashboard_page.scroll.verticalScrollBar().setValue(600)
        screenshot(target, f"{page}.png")
        if page == "editor":
            target.findChild(type(window.dashboard_page.scroll)).verticalScrollBar().setValue(900)
            screenshot(target, "editor_save.png")
        window.lines = []
        application.quit()
    QTimer.singleShot(600, finish)
    application.exec()
    window.lines = []
    window.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path)
    parser.add_argument("--capture")
    args = parser.parse_args()
    if args.capture:
        capture(args.data, args.capture)
    elif args.data:
        if (args.data / "gestion.sqlite3").exists():
            raise SystemExit("Usa una carpeta de revisión nueva para no duplicar ejemplos.")
        check(args.data)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            check(Path(tmp))
