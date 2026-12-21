"""Pruebas de los caminos cortos con el teclado y el asistente de importación."""
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QLineEdit, QMessageBox, QPushButton

from calculadora_costes.client_import_ui import ClientImportDialog
from calculadora_costes.management_ui import ContactDialog
from calculadora_costes.offer_ui import OfferDialog
from calculadora_costes.documents import export_offer
from calculadora_costes.ui import CostCalculatorWindow

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]


class ClientFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.w = CostCalculatorWindow(storage_dir=self.root / "gestion")
        self.show(self.w)

    def tearDown(self):
        self.w.hide()
        self.w.deleteLater()
        APP.processEvents()
        self.temp.cleanup()

    @staticmethod
    def show(widget):
        widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        widget.show()
        APP.processEvents()

    def test_from_keyboard_to_stored_offer_and_back(self):
        w = self.w
        self.assertEqual(w.current_page, "budget")
        self.assertFalse(w.quantity.text())
        self.assertFalse(w.save_button.isEnabled())
        company = w.business.save_contact({"name":"Gráficas de Prueba", "code":"00087", "nif":"DEMO-2"})
        w.business.save_contact({"name":"Otra imprenta", "nif":"DEMO-3"})
        w.customer.refresh()
        for value in ("graficas", "00087", "demo2"):
            w.customer.clear()
            QTest.keyClicks(w.customer.lineEdit(), value)
            selector = w.customer.completer()
            self.assertEqual(selector.completionCount(), 1)
            QTest.keyClick(selector.popup(), Qt.Key.Key_Down)
            QTest.keyClick(selector.popup(), Qt.Key.Key_Return)
            APP.processEvents()
            self.assertEqual(w.customer.selected_contact()["id"], company["id"])
            self.assertEqual(w.customer.text(), "Gráficas de Prueba")
        QTest.keyClicks(w.title, "Libros azules")
        QTest.keyClicks(w.quantity, "4.000")
        QTest.keyClick(w.quantity, Qt.Key.Key_Return)
        self.assertEqual(w.lines[0].quantity, 4000)
        self.assertTrue(w.save_button.isEnabled())
        self.assertFalse(w.quantity.text())
        w.quantity.setText("50")
        self.assertFalse(w.save_button.isEnabled())
        w.save_budget()
        self.assertFalse(w.saved_record)
        w.quantity.clear()
        w.remove_line_button.click()
        self.assertFalse(w.lines)
        w.undo_button.click()
        self.assertEqual(w.lines[0].quantity, 4000)
        w.save_button.click()
        self.assertEqual(w.saved_record["contact_id"], company["id"])
        self.assertTrue(w.offer_button.isVisible())
        self.assertTrue(w.saved_record["synthetic"])
        w.show_page("contacts")
        w.contacts_page.search.setText("demo2")
        w.contacts_page.history_button.click()
        self.assertEqual(w.history_table.rowCount(), 1)
        w.copy_budget_button.click()
        self.assertFalse(w.saved_record)
        self.assertEqual(w.customer.selected_contact()["code"], "00087")
        w.title.setText("Otro trabajo")
        w.save_button.click()
        self.assertEqual(len(w.store.list_records()[0]), 2)

    def test_warnings_show_the_whole_text_of_their_buttons(self):
        warning = QMessageBox(self.w)
        warning.setText("Hay cambios.")
        for text in ("Descartar cambios", "Seguir editando"):
            warning.addButton(text, QMessageBox.ButtonRole.ActionRole)
        self.show(warning)
        for control in warning.buttons():
            self.assertGreaterEqual(control.width(), control.sizeHint().width(), control.text())
        warning.close()

    def test_quick_guide_opens_local_pdf(self):
        with patch("calculadora_costes.ui.QDesktopServices.openUrl", return_value=True) as open_url:
            self.w.guide_button.click()
        path = Path(open_url.call_args.args[0].toLocalFile())
        self.assertEqual(path, ROOT / "docs" / "Guia-rapida-BJC.pdf")
        self.assertTrue(path.read_bytes().startswith(b"%PDF-"))

    def test_quick_customer_saves_only_after_confirmation_and_reuses_an_existing_name(self):
        w = self.w
        dialog = ContactDialog(w.business, w, quick=True)
        self.show(dialog)
        self.assertFalse(dialog.fields["address"].isVisible())
        dialog.more.click()
        self.assertTrue(dialog.fields["address"].isVisible())
        dialog.fields["phone"].setText("00000")
        dialog.more.click()
        dialog.save()
        self.assertTrue(dialog.message.isVisible())
        self.assertFalse(w.business.contacts())
        dialog.fields["name"].setText("Gráficas de Ensayo")
        dialog.save()
        original = dialog.result_contact
        self.assertEqual(original["phone"], "00000")
        second = ContactDialog(w.business, w, {"name":"graficas de ensayo"}, quick=True)
        self.show(second)
        with patch.object(QMessageBox, "exec", return_value=0):
            second.save()
        self.assertIsNone(second.result_contact)
        self.assertTrue(second.isVisible())
        def existing(box):
            next(b for b in box.buttons() if b.text() == "Usar ficha existente").click()
        with patch.object(QMessageBox, "exec", existing):
            second.save()
        self.assertEqual(second.result_contact, original)
        self.assertEqual(len(w.business.contacts()), 1)

    def test_click_replaces_a_chosen_service_or_client_but_preserves_partial_searches(self):
        w = self.w
        first = w.business.save_contact({"name":"Brisa de Papel", "code":"00017"})
        second = w.business.save_contact({"name":"Ediciones Norte", "code":"00018"})
        w.customer.refresh()
        w.budget_for(first)
        for field, query in ((w.customer, "norte"), (w.product_combo, "mate")):
            edit = field.lineEdit()
            QTest.mouseClick(edit, Qt.MouseButton.LeftButton)
            self.assertEqual(edit.selectedText(), field.itemText(field.currentIndex()))
            QTest.keyClicks(edit, query)
            self.assertEqual(edit.text(), query)
            self.assertEqual(field.completer().completionCount(), 1)
            popup = field.completer().popup()
            QTest.keyClick(popup, Qt.Key.Key_Down)
            QTest.keyClick(popup, Qt.Key.Key_Return)
            APP.processEvents()
        self.assertEqual(w.customer.selected_contact()["id"], second["id"])
        self.assertEqual(w._selected_product().code, "AC001")
        edit.setText("laminad")
        QTest.mouseClick(edit, Qt.MouseButton.LeftButton)
        self.assertFalse(edit.hasSelectedText())
        QTest.keyClick(edit, Qt.Key.Key_End)
        QTest.keyClicks(edit, "o")
        self.assertEqual(edit.text(), "laminado")

    def test_first_click_replaces_the_default_percentage_instead_of_joining_digits(self):
        w = self.w
        w.customer.setText("Editorial de prueba")
        w.quantity.setText("800")
        w.add_button.click()
        field = w.benefit_percent
        self.assertEqual(field.text(), "25")
        QTest.mouseClick(field, Qt.MouseButton.LeftButton)
        QTest.keyClicks(field, "30")
        self.assertEqual(field.text(), "30")
        self.assertEqual(w.result.final_price, Decimal("2047.50"))
        QTest.mouseClick(field, Qt.MouseButton.LeftButton)
        self.assertFalse(field.hasSelectedText())
        w.save_button.click()
        self.assertEqual(w.saved_record["benefit_percent"], "30")

    def test_service_search_never_adds_a_previous_choice_and_repeats_units_explicitly(self):
        w = self.w
        w.customer.setText("Editorial de prueba")
        w.title.setText("Catálogo de otoño")
        w._focus_service()
        QTest.keyClicks(w.product_combo.lineEdit(), "rustica")
        self.assertEqual(w.product_combo.completer().completionCount(), 2)
        w.quantity.setText("80")
        w.add_line()
        self.assertFalse(w.lines)
        self.assertFalse(w.add_button.isEnabled())
        w.product_combo.setEditText("EN001")
        w.add_button.click()
        self.assertEqual(w.lines[0].quantity, 80)
        def correct(dialog):
            self.show(dialog)
            field = dialog.findChild(QLineEdit)
            apply = next(b for b in dialog.findChildren(QPushButton) if b.isDefault())
            self.assertFalse(field.text())
            for value in ("", "0", "80", "1,5"):
                field.setText(value)
                self.assertFalse(apply.isEnabled())
            field.clear()
            QTest.mouseClick(field, Qt.MouseButton.LeftButton)
            QTest.keyClicks(field, "800")
            self.assertTrue(any("de 80 a 800" in label.text() for label in dialog.findChildren(QLabel)))
            self.assertTrue(apply.isEnabled())
            self.assertEqual(w.lines[0].quantity, 80)
            QTest.keyClick(field, Qt.Key.Key_Return)
            return dialog.result()

        with patch.object(QDialog, "exec", correct):
            w.edit_line_button.click()
        self.assertEqual(w.lines[0].quantity, 800)
        w._focus_service()
        QTest.keyClicks(w.product_combo.lineEdit(), "mate")
        popup = w.product_combo.completer().popup()
        QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
        APP.processEvents()
        self.assertEqual(w._selected_product().code, "AC001")
        self.assertTrue(w.repeat_button.isVisible())
        w.repeat_button.click()
        self.assertEqual(w.quantity.text(), "800")
        self.assertEqual(len(w.lines), 1)
        self.assertFalse(w.save_button.isEnabled())
        QTest.mouseClick(w.quantity, Qt.MouseButton.LeftButton)
        QTest.keyClicks(w.quantity, "800")
        self.assertEqual(w.quantity.text(), "800")
        w.add_button.click()
        self.assertEqual(w.result.base_cost, Decimal("1839.00"))
        self.assertEqual(w.result.final_price, Decimal("2298.75"))
        w.quantity.setText("200")
        self.assertIn("1.000", w.product_hint.text())
        self.assertEqual(w.add_button.text(), "Sumar")
        w.add_button.click()
        self.assertEqual(w.lines[1].quantity, 1000)
        w.undo_button.click()
        self.assertEqual(w.lines[1].quantity, 800)
        w.presets[25].click()
        self.assertTrue(w.presets[25].isChecked())

    def test_saved_offer_primary_action_stays_in_place_and_changes_create_a_copy(self):
        w = self.w
        w.resize(1244, 618)
        w.load_example()
        APP.processEvents()
        center = w.save_button.mapTo(w, w.save_button.rect().center())
        w.save_button.click()
        APP.processEvents()
        original = w.saved_record
        self.assertTrue(w.offer_button.rect().contains(w.offer_button.mapFrom(w, center)))
        self.assertFalse(w.preview_button.rect().contains(w.preview_button.mapFrom(w, center)))
        self.assertEqual(w.content_scroll.verticalScrollBar().maximum(), 0)
        w.title.setText("Impresión revisada")
        self.assertEqual(w.save_button.text(), "Guardar copia")
        self.assertFalse(w.offer_button.isVisible())
        w.save_button.click()
        self.assertNotEqual(w.saved_record["id"], original["id"])
        self.assertIn(original, w.store.list_records()[0])
        w.clear_budget()
        self.assertEqual(w.save_button.text(), "Guardar presupuesto")
        self.assertFalse(w.saved_tools.isVisible())

    def test_compact_budget_repeats_client_and_job_and_allows_a_percentage_sign(self):
        w = self.w
        w.setMinimumSize(895, 440)
        w.resize(924, 450)
        w.customer.setText("Brisa de Papel")
        w.title.setText("Catálogo · 800")
        w.quantity.setText("800")
        w.add_button.click()
        w.benefit_percent.setText("25 %")
        w.save_button.click()
        APP.processEvents()
        self.assertEqual(w.saved_record["totals"]["final_price"], "1968.75")
        self.assertEqual(w.compact_job.text(), w.customer.text() + "\n" + w.title.text())
        self.assertTrue(w.compact_job.isVisible())
        self.assertEqual(w.content_scroll.verticalScrollBar().maximum(), 0)
        w.title.setText("Cubiertas impresas " * 8)
        self.assertTrue(w.compact_job.text().endswith("…"))
        self.assertIn(w.title.text().strip(), w.compact_job.toolTip())
        w.resize(1244, 618)
        self.assertFalse(w.compact_job.isVisible())
        w.resize(895, 520)
        APP.processEvents()
        self.assertEqual(w.surface.minimumWidth(), max(640, w.views["budget"].minimumSizeHint().width()))
        self.assertTrue(w.contacts_page.table.isColumnHidden(4))
        w.navigate("contacts")
        self.assertFalse(w.contacts_page.import_button.isHidden())
        w.resize(1244, 618)
        self.assertFalse(w.contacts_page.table.isColumnHidden(4))

    def test_renamed_recipient_cannot_preview_an_offer_with_the_previous_name(self):
        w = self.w
        contact = w.business.save_contact({"name":"Imprenta Norte", "code":"00019"})
        w.budget_for(contact)
        w.quantity.setText("40")
        w.add_button.click()
        w.save_button.click()
        original = w.saved_record
        w.navigate("contacts")
        w.business.save_contact(dict(contact, name="Imprenta Sur"), contact["id"])
        w.customer.refresh()
        w.navigate("budget")
        self.assertEqual(w.customer.text(), "Imprenta Sur")
        self.assertFalse(w.offer_button.isVisible())
        self.assertEqual(w.save_button.text(), "Guardar copia")
        w.save_button.click()
        self.assertEqual(w.saved_record["customer"], "Imprenta Sur")
        self.assertEqual(w.saved_record["contact_id"], contact["id"])
        self.assertIn(original, w.store.list_records()[0])
        w.navigate("history")
        w.history_search.setText(original["id"])
        w.open_budget_button.click()
        self.assertEqual(w.customer.text(), original["customer"])
        self.assertEqual(w.saved_record, original)

    def test_pdf_preview_can_reopen_and_exports_the_bytes_that_were_reviewed(self):
        w = self.w
        w.load_example()
        w.save_budget()
        path = export_offer(w.saved_record, ROOT, w.storage_dir / "ofertas")
        data = path.read_bytes()
        dialog = OfferDialog(w, path, w.metrics["total"].text())
        self.show(dialog)
        self.assertEqual(dialog.document.pageCount(), 1)
        dialog.fit.click()
        self.assertEqual(dialog.view.zoomMode(), dialog.view.ZoomMode.FitInView)
        dialog.fit.click()
        self.assertEqual(dialog.view.zoomMode(), dialog.view.ZoomMode.FitToWidth)
        # Simula la sustitución del fichero local mientras el cliente revisa la vista previa.
        path.replace(self.root / "anterior.pdf")
        destination = self.root / "Oferta de prueba.pdf"
        with patch("calculadora_costes.offer_ui.QFileDialog.getSaveFileName", return_value=("", "")):
            dialog.copy.click()
        self.assertFalse(destination.exists())
        with patch("calculadora_costes.offer_ui.QFileDialog.getSaveFileName", return_value=(str(destination), "")):
            dialog.copy.click()
        self.assertEqual(destination.read_bytes(), data)
        with patch("calculadora_costes.offer_ui.QFileDialog.getSaveFileName", return_value=(str(path), "")), \
                patch.object(QMessageBox, "warning") as notice:
            dialog.copy.click()
            notice.assert_called_once()
        self.assertFalse(path.exists())
        dialog.reject()
        with patch.object(OfferDialog, "exec", return_value=0) as show:
            w.offer_button.click()
            show.assert_called_once()
        self.assertTrue(path.is_file())

    def test_cancel_does_not_discard_work_or_assign_duplicate_name(self):
        w = self.w
        for code in ("01", "02"):
            w.business.save_contact({"name":"Dos sedes", "code":code})
        w.customer.refresh()
        w.customer.setText("Dos sedes")
        w.quantity.setText("500")
        w.add_button.click()
        self.assertFalse(w.save_button.isEnabled())
        w.customer.setCurrentIndex(1)
        self.assertTrue(w.save_button.isEnabled())
        with patch.object(QMessageBox, "exec", return_value=0):
            w.start_button.click()
        self.assertEqual(len(w.lines), 1)
        self.assertEqual(w.customer.currentIndex(), 1)

    def test_exact_code_and_nif_fill_name_but_inactive_clients_cannot_be_chosen(self):
        w = self.w
        active = w.business.save_contact({"name":"Imprenta Azul", "code":"00025", "nif":"NIF-ABC"})
        w.business.save_contact({"name":"Imprenta Roja", "code":"00035", "nif":"NIF-DEF", "active":False})
        w.customer.refresh()
        self.assertEqual(w.customer.count(), 1)
        w.quantity.setText("50")
        w.add_line()
        for value in ("00035", "Imprenta Roja", "nifdef"):
            w.customer.setText(value)
            self.assertFalse(w.save_button.isEnabled())
            self.assertIn("inactivo", w.status.text())
        w.contact_button.click()
        self.assertEqual(w.current_page, "contacts")
        self.assertEqual(w.contacts_page.selected()["code"], "00035")
        w.navigate("budget")
        w.customer.clear()
        w.customer.setFocus()
        QTest.keyClicks(w.customer.lineEdit(), "00025")
        # La ventana de prueba permanece oculta y Windows no le asigna el foco real.
        APP.sendEvent(w.customer.lineEdit(), QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.TabFocusReason))
        APP.processEvents()
        self.assertEqual(w.customer.text(), "Imprenta Azul")
        w.customer.setText("nifabc")
        w.save_budget()
        self.assertEqual(w.saved_record["customer"], "Imprenta Azul")
        self.assertEqual(w.saved_record["contact_id"], active["id"])

    def test_excel_empty_front_page_can_change_sheet(self):
        book = Workbook()
        book.create_sheet("Listado").append(["Nombre", "NIF"])
        book["Listado"].append(["Taller", "DEMO"])
        path = self.root / "Lote.xlsx"
        book.save(path)
        book.close()
        dialog = ClientImportDialog(self.w, path)
        self.show(dialog)
        self.assertTrue(dialog.sheets.isVisible())
        self.assertFalse(dialog.proceed.isEnabled())
        dialog.load("Listado")
        self.assertTrue(dialog.proceed.isEnabled())
        dialog.proceed.click()
        self.assertEqual(dialog.number, 1)
        dialog.reject()
        self.assertEqual(self.w.business.contacts(), [])

    def test_review_is_mandatory_and_conflicts_are_visible(self):
        w = self.w
        path = self.root / "Listado.csv"
        path.write_text("Nombre;NIF;Teléfono;Días\nOriginal;DE-MO;0000;60\nAlta;OTRO;;30\nFalta plazo;TEST;;999\n",
                        encoding="cp1252")
        existing = w.business.save_contact({"name":"Original", "nif":"DEMO", "phone":"1111"})
        dialog = ClientImportDialog(w, path)
        self.show(dialog)
        dialog.proceed.click()
        self.assertFalse(dialog.backup)
        self.assertEqual(dialog.number, 1)
        self.assertFalse(dialog.update_box.isChecked())
        self.assertTrue(dialog.report.isVisible())
        self.assertIn("1111", dialog.detail.toPlainText())
        self.assertIn("0000", dialog.detail.toPlainText())
        dialog.update_box.click()
        self.assertEqual(dialog.number, 2)
        dialog.back.click()
        self.assertEqual(len(w.business.contacts()), 1)
        dialog.proceed.click()
        self.assertFalse(dialog.update_box.isChecked())
        dialog.proceed.click()
        self.assertTrue(dialog.backup.is_file())
        self.assertEqual(len(w.business.contacts()), 2)
        self.assertEqual(w.business.contact(existing["id"])["phone"], "1111")
        self.assertEqual(dialog.table.rowCount(), 1)
        self.assertIn("plazo", dialog.detail.toPlainText())
        dialog.proceed.click()
        with patch.object(w.contacts_page, "import_contacts") as review:
            w.review_clients(ROOT / "docs" / "ejemplo_clientes_erp.json")
            review.assert_called_once_with(path=ROOT / "docs" / "ejemplo_clientes_erp.json")
            self.assertEqual(w.current_page, "contacts")

    def test_copy_tariffs_does_not_turn_same_prices_into_live_prices(self):
        path = self.root / "Mis precios.xlsx"
        sample = self.w.sample_catalog.read_bytes()
        with patch("calculadora_costes.ui.QFileDialog.getSaveFileName", return_value=(str(path), "")), \
             patch("calculadora_costes.ui.os.startfile", create=True) as launch:
            self.w.open_catalog()
            launch.assert_called_once_with(str(path))
        self.assertEqual(path.read_bytes(), sample)
        self.assertEqual(self.w.sample_catalog.read_bytes(), sample)
        self.w.reload_catalog()
        self.assertTrue(self.w.using_sample)
        self.assertEqual(self.w.catalog_path, path)

    def test_compare_new_rates_is_explicit_reversible_and_never_rewrites_the_original(self):
        w = self.w
        w.products[0] = replace(w.products[0], unit_cost=Decimal("2"))
        w._product_options()
        w.load_example()
        w.save_budget()
        original = w.saved_record
        self.assertEqual(w.result.final_price, Decimal("9368.75"))
        self.assertTrue(w.review_prices_button.isVisible())
        with patch.object(QMessageBox, "exec", lambda box: box.defaultButton().click()):
            w.review_prices()
        self.assertIs(w.saved_record, original)
        self.assertEqual(w.result.final_price, Decimal("9368.75"))

        def accept(box):
            self.assertIn("10.118,75", box.text())
            next(b for b in box.buttons() if b.text()=="Aplicar tarifas actuales").click()

        with patch.object(QMessageBox, "exec", accept):
            w.review_prices()
        self.assertIsNone(w.saved_record)
        self.assertFalse(w.review_prices_button.isVisible())
        self.assertEqual(w.result.final_price, Decimal("10118.75"))
        w.undo_line()
        self.assertEqual(w.result.final_price, Decimal("9368.75"))
        self.assertEqual(w.store.list_records()[0], [original])

    def test_ebp_directory_requires_review_and_can_search_secondary_contact(self):
        examples = ROOT / "docs" / "ejemplo-ebp"
        dialog = ClientImportDialog(self.w, examples)
        self.show(dialog)
        self.assertEqual(dialog.origin.currentIndex(), 1)
        self.assertTrue(dialog.attachments.isVisible())
        self.assertEqual(len(dialog.source.related), 2)
        dialog.link_buttons["Contactos"].click()
        self.assertEqual(len(dialog.source.related), 1)
        with patch("calculadora_costes.client_import_ui.QFileDialog.getOpenFileName",
                   return_value=(str(examples / "Contactos.csv"), "")):
            dialog.link_buttons["Contactos"].click()
        dialog.proceed.click()
        self.assertEqual(dialog.number, 2)
        self.assertEqual(self.w.business.contacts(), [])
        self.assertIn("inactivas 1", dialog.counts.text())
        dialog.proceed.click()
        self.assertTrue(dialog.backup.is_file())
        dialog.proceed.click()
        self.w.show_page("contacts")
        self.w.contacts_page.search.setText("almacen@example.invalid")
        self.assertEqual(self.w.contacts_page.selected()["code"], "00017")
        self.w.contacts_page.search.setText("00018")
        self.assertFalse(self.w.contacts_page.new_budget.isEnabled())

    def test_ebp_folder_menu_routes_to_preview_and_cancel_stays_empty(self):
        page = self.w.contacts_page
        example = ROOT / "docs" / "ejemplo-ebp"
        action, = [a for a in page.import_button.menu().actions() if "EBP" in a.text()]
        with patch("calculadora_costes.management_ui.QFileDialog.getExistingDirectory",
                   side_effect=["", str(example)]), patch.object(page, "import_contacts") as review:
            action.trigger()
            review.assert_not_called()
            action.trigger()
            review.assert_called_once_with(path=str(example))
        self.assertEqual(self.w.business.contacts(), [])
