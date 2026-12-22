"""Los desplegables se manejan con ratón y teclado, y caben siempre en la pantalla."""

import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QDate, QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent, QStandardItem, QStandardItemModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QVBoxLayout

from calculadora_costes import glass, popups
from calculadora_costes.business import search_key
from calculadora_costes.management_ui import SearchCombo
from calculadora_costes.popups import DateField, MenuSkin, Select, Sheet, seat
from calculadora_costes.theme import PALETTE, color, prepare_application
from calculadora_costes.ui import CostCalculatorWindow
from calculadora_costes.ui_widgets import Surface, button
from tests.test_theme import contrast

APP = QApplication.instance() or QApplication([])
prepare_application(APP)
SOURCE = Path(popups.__file__).parent
KEY = Qt.Key


class SeatTests(unittest.TestCase):
    SCREEN = QRect(0, 0, 1280, 700)

    class Window:
        def __init__(self, x, y, w, h):
            self.place = QRect(x, y, w, h)

        def mapToGlobal(self, point):
            return self.place.topLeft() + point

        def size(self):
            return self.place.size()

    def test_opens_below_above_or_outside_the_window(self):
        window = self.Window(40, 40, 1200, 600)
        field = QRect(300, 200, 200, 40)
        self.assertEqual(seat(field, QSize(200, 200), window, self.SCREEN).topLeft(), QPoint(300, 246))
        low = seat(QRect(300, 560, 200, 40), QSize(200, 200), window, self.SCREEN)
        self.assertLess(low.bottom(), 560)
        small = seat(QRect(500, 280, 200, 40), QSize(200, 300), self.Window(480, 250, 300, 150), self.SCREEN)
        self.assertEqual(small.top(), 326)

    def test_a_long_list_opens_below_when_its_first_rows_fit(self):
        window = self.Window(0, 0, 1244, 618)
        below = seat(QRect(300, 320, 300, 40), QSize(300, 380), window, self.SCREEN, least=212)
        self.assertEqual(below.top(), 366)
        self.assertGreaterEqual(below.height(), 212)
        self.assertLess(below.bottom(), 618)
        above = seat(QRect(300, 420, 300, 40), QSize(300, 380), window, self.SCREEN, least=212)
        self.assertLess(above.bottom(), 420)

    def test_never_leaves_the_screen(self):
        window = self.Window(0, 0, 1280, 700)
        for x in (0, 400, 1200):
            for y in range(0, 660, 60):
                for size, least in ((QSize(320, 354), 0), (QSize(460, 500), 200), (QSize(90, 60), 0), (QSize(300, 690), 0)):
                    with self.subTest(x=x, y=y, size=size):
                        place = seat(QRect(x, y, 80, 40), size, window, self.SCREEN, least)
                        self.assertTrue(self.SCREEN.contains(place), place)


class PopupTests(unittest.TestCase):
    def setUp(self):
        self.window = Surface()
        self.window.resize(900, 640)
        self.box = QVBoxLayout(self.window)
        self.box.setContentsMargins(40, 40, 500, 40)
        self.box.addStretch(1)

    def tearDown(self):
        while APP.activePopupWidget():
            APP.activePopupWidget().close()
        self.window.close()
        self.window.deleteLater()
        APP.processEvents()

    def show(self, control):
        self.box.insertWidget(0, control)
        self.window.show()
        APP.processEvents()
        return control

    def options(self, *names, kind=Select):
        combo = kind()
        combo.addItems(names or ("Uno", "Dos", "Tres"))
        return self.show(combo)

    def test_keyboard_chooses_once_and_escape_changes_nothing(self):
        combo, seen = self.options(), []
        combo.activated.connect(seen.append)
        combo.setFocus()
        QTest.keyClick(combo, KEY.Key_Down, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(combo.popover.isVisible())
        self.assertTrue(combo.view().isVisible())
        QTest.keyClick(combo.view(), KEY.Key_Down)
        QTest.keyClick(combo.view(), KEY.Key_Return)
        self.assertFalse(combo.popover.isVisible())
        self.assertEqual((combo.currentText(), seen), ("Dos", [1]))
        combo.showPopup()
        QTest.keyClick(combo.view(), KEY.Key_End)
        QTest.keyClick(combo.view(), KEY.Key_Escape)
        self.assertFalse(combo.popover.isVisible())
        self.assertEqual((combo.currentText(), seen), ("Dos", [1]))

    def test_mouse_opens_chooses_and_closes(self):
        combo, seen = self.options(), []
        combo.activated.connect(seen.append)
        QTest.mouseClick(combo, Qt.MouseButton.LeftButton)
        self.assertTrue(combo.popover.isVisible())
        view = combo.view()
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=view.visualRect(view.model().index(2, 0)).center())
        self.assertEqual((combo.currentText(), seen, combo.popover.isVisible()), ("Tres", [2], False))
        combo.showPopup()
        QTest.mouseClick(combo.popover, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
        self.assertFalse(combo.popover.isVisible())
        self.assertEqual(seen, [2])

    def test_a_click_on_its_own_field_does_not_open_it_again(self):
        combo = self.options()
        combo.showPopup()
        popover = combo.popover
        place = QPointF(combo.mapToGlobal(combo.rect().center()))
        APP.sendEvent(popover, QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(popover.mapFromGlobal(place.toPoint())), place,
                                           Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
        self.assertFalse(popover.isVisible())
        self.assertTrue(popover.testAttribute(Qt.WidgetAttribute.WA_NoMouseReplay))

    def test_long_lists_scroll_and_show_the_current_option(self):
        combo = self.options(*(f"Opción {n}" for n in range(60)))
        combo.setCurrentIndex(45)
        combo.showPopup()
        view = combo.view()
        self.assertTrue(view.viewport().rect().contains(view.visualRect(view.model().index(45, 0))))
        self.assertGreater(view.verticalScrollBar().maximum(), 0)
        self.assertTrue(self.window.screen().availableGeometry().contains(combo.popover.sheet.goal.toRect().translated(combo.popover.pos())))

    def test_reopening_reads_the_options_again(self):
        combo = self.options("Uno")
        for names in (["Uno"], ["Uno", "Dos", "Tres", "Cuatro"], ["Dos"]):
            combo.clear()
            combo.addItems(names)
            combo.showPopup()
            self.assertEqual(combo.view().height(), popups.ROW * len(names))
            combo.hidePopup()
        combo.clear()
        combo.showPopup()
        self.assertFalse(combo.popover.isVisible())

    def search(self):
        combo = SearchCombo()
        model = QStandardItemModel(combo)
        for name in ("Rústica fresada · EN001", "Rústica cosida · EN002", "Tapa dura · EN003"):
            item = QStandardItem(name)
            item.setData(search_key(name), Qt.ItemDataRole.UserRole + 1)
            model.appendRow(item)
        combo.setModel(model)
        combo.completer().setModel(model)
        return self.show(combo)

    def test_search_filters_without_touching_the_text(self):
        combo = self.search()
        edit = combo.lineEdit()
        edit.setFocus()
        edit.selectAll()
        QTest.keyClicks(edit, "rust")
        self.assertTrue(combo.found.isVisible())
        self.assertEqual(combo.results.height(), 2 * popups.ROW)
        rows = combo.results
        rows.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(20, 60), QPointF(), Qt.MouseButton.NoButton,
                                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        self.assertEqual((rows.hot.row(), edit.text()), (1, "rust"))
        # Las teclas llegan a la hoja y siguen escribiendo en el campo.
        QTest.keyClicks(combo.found, "ica c")
        self.assertEqual(edit.text(), "rustica c")
        self.assertEqual(rows.height(), popups.ROW)
        QTest.mouseClick(rows.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.assertFalse(combo.found.isVisible())
        self.assertEqual(combo.currentText(), "Rústica cosida · EN002")
        combo.showPopup()
        self.assertEqual(combo.view().height(), 3 * popups.ROW)

    def test_keys_reach_the_field_once_and_never_loop(self):
        combo, sent = self.search(), []
        combo.lineEdit().setFocus()
        combo.lineEdit().selectAll()
        QTest.keyClicks(combo.lineEdit(), "r")
        combo.lineEdit().textEdited.connect(sent.append)
        with patch.object(sys, "excepthook") as failed, patch("sys.stderr", io.StringIO()) as errors:
            for key in (KEY.Key_U, KEY.Key_Shift, KEY.Key_F9, KEY.Key_Control, KEY.Key_Backspace):
                QTest.keyClick(combo.found, key)
            failed.assert_not_called()
        self.assertEqual(errors.getvalue(), "")
        self.assertEqual(sent, ["ru", "r"])

    def test_search_marks_the_match_with_accents(self):
        rows = self.search().results
        for text, name, expected in (("rust", "Rústica fresada", "Rúst"), ("afre", "Rústica fresada", "a fre"), ("ñ", "Año", "ñ"),
                                     ("zz", "Rústica", ""), ("", "Rústica", "")):
            rows.needle = search_key(text)
            start, end = rows.match(name)
            self.assertEqual(name[start:end], expected)

    def test_menu_keeps_its_actions(self):
        done, control = [], button("Más opciones")
        menu = QMenu(control)
        menu.addAction("Primera", lambda: done.append(1))
        menu.addAction("Apagada", lambda: done.append(2)).setEnabled(False)
        menu.addAction("Tercera", lambda: done.append(3))
        control.setMenu(menu)
        self.show(control)
        menu.popup(control.mapToGlobal(QPoint(0, control.height())))
        APP.processEvents()
        self.assertTrue(control.opened)
        QTest.keyClick(menu, KEY.Key_Down)
        QTest.keyClick(menu, KEY.Key_Down)
        QTest.keyClick(menu, KEY.Key_Return)
        self.assertEqual(done, [3])
        self.assertFalse(control.opened)
        menu.popup(QPoint(200, 200))
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=QPoint(3, 3))
        self.assertFalse(menu.isVisible())
        self.assertEqual(done, [3])

    def test_context_menu_is_drawn_once_with_its_shortcuts(self):
        combo = self.search()
        menu = combo.lineEdit().createStandardContextMenu()
        MenuSkin(menu)
        menu.popup(QPoint(300, 200))
        APP.processEvents()
        image = menu.grab().toImage()
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        menu.close()
        menu.deleteLater()

    def date(self, low=None, high=None):
        field = DateField(QDate(2026, 12, 22))
        if low:
            field.setMinimumDate(low)
        if high:
            field.setMaximumDate(high)
        return self.show(field)

    def test_calendar_with_mouse(self):
        field = self.date()
        QTest.mouseClick(field, Qt.MouseButton.LeftButton, pos=QPoint(field.width() - 20, 20))
        self.assertTrue(field.popover.isVisible())
        days = field.calendar.days
        self.assertEqual(field.calendar.title.text(), "Diciembre 2026")
        field.calendar.before.click()
        self.assertEqual(field.calendar.title.text(), "Noviembre 2026")
        cell = next(n for n, (_, day, _, _) in enumerate(days.cells()) if day == QDate(2026, 11, 5))
        QTest.mouseClick(days, Qt.MouseButton.LeftButton, pos=days.rect_of(cell).center().toPoint())
        self.assertFalse(field.popover.isVisible())
        self.assertEqual(field.date(), QDate(2026, 11, 5))

    def test_calendar_with_keyboard(self):
        field = self.date()
        QTest.keyClick(field, KEY.Key_F4)
        days = field.calendar.days
        for key in (KEY.Key_Down, KEY.Key_Right, KEY.Key_PageDown):
            QTest.keyClick(days, key)
        self.assertEqual(field.date(), QDate(2026, 12, 22))
        self.assertIn("30 de enero de 2027", days.accessibleName())
        QTest.keyClick(days, KEY.Key_Return)
        self.assertEqual(field.date(), QDate(2027, 1, 30))
        QTest.keyClick(field, KEY.Key_F4)
        QTest.keyClick(days, KEY.Key_Up)
        QTest.keyClick(days, KEY.Key_Escape)
        self.assertFalse(field.popover.isVisible())
        self.assertEqual(field.date(), QDate(2027, 1, 30))

    def test_calendar_changes_month_and_year(self):
        field = self.date()
        field.show_calendar()
        calendar, days = field.calendar, field.calendar.days
        calendar.title.click()
        self.assertEqual((calendar.title.text(), len(days.cells())), ("2026", 12))
        calendar.after.click()
        self.assertEqual(calendar.title.text(), "2027")
        QTest.mouseClick(days, Qt.MouseButton.LeftButton, pos=days.rect_of(1).center().toPoint())
        self.assertEqual(calendar.title.text(), "Febrero 2027")
        self.assertTrue(field.popover.isVisible())
        self.assertEqual(field.date(), QDate(2026, 12, 22))

    def test_calendar_respects_its_limits(self):
        field = self.date(QDate(2026, 12, 10), QDate(2026, 12, 24))
        field.show_calendar()
        calendar, days = field.calendar, field.calendar.days
        self.assertFalse(calendar.before.isEnabled())
        self.assertFalse(calendar.after.isEnabled())
        allowed = [day.day() for _, day, _, enabled in days.cells() if enabled]
        self.assertEqual(allowed, list(range(10, 25)))
        QTest.keyClick(days, KEY.Key_PageDown)
        QTest.keyClick(days, KEY.Key_Return)
        self.assertEqual(field.date(), QDate(2026, 12, 24))

    def test_flat_choice_has_no_glass(self):
        combo = Select(flat=True)
        combo.addItem("Nombre")
        self.show(combo)
        self.assertIsNone(combo.layer)

    @unittest.skipUnless(glass.engine(), "Este equipo no dibuja el cristal")
    def test_text_is_readable_over_the_darkest_background(self):
        dark = glass.canvas(QSize(300, 200), 1, color("blue900"))
        back = glass.engine().texture(dark)
        lens = glass.sheet_lens(QRect(30, 20, 240, 130).toRectF(), 20)
        image = glass.engine().draw(lens, back, None, QRect(0, 0, 300, 200), 1, color("paper"))
        glass.engine().release(back)
        for y in range(34, 136, 6):
            ground = image.pixelColor(150, y).name()
            for ink in ("ink", "muted", "blue600", "blue700", "hint"):
                self.assertGreaterEqual(contrast(PALETTE[ink], ground), 4.5, (ink, y, ground))

    def test_sheet_and_controls_let_go_of_their_resources(self):
        combo = self.options()
        for _ in range(3):
            combo.showPopup()
            APP.processEvents()
            combo.hidePopup()
        self.assertIsNone(combo.popover.sheet.back)
        self.assertNotIn(combo.popover.sheet.step, glass.clock().steps)
        self.assertTrue(Sheet.PAD.bottom())


class ScreensTests(unittest.TestCase):
    def test_screens_use_the_shared_controls(self):
        for path in [SOURCE / "ui.py", *SOURCE.glob("*_ui.py")]:
            code = path.read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"\b(?:QComboBox|QDateEdit|QCalendarWidget)\(", code), [], path.name)

    def test_real_window_opens_every_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            window = CostCalculatorWindow(storage_dir=Path(folder))
            window.show()
            try:
                for page in window.views:
                    window.navigate(page)
                    APP.processEvents()
                    for combo in window.findChildren(popups.Dropdown):
                        if combo.isVisible() and combo.isEnabled() and combo.count():
                            before = combo.currentIndex()
                            combo.showPopup()
                            APP.processEvents()
                            self.assertTrue(combo.popover.isVisible())
                            combo.hidePopup()
                            self.assertEqual(combo.currentIndex(), before)
            finally:
                window.dirty = False
                window.close()
                window.deleteLater()
                APP.processEvents()


if __name__ == "__main__":
    unittest.main()
