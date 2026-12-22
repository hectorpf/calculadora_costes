"""La interfaz toma todos sus colores de la paleta y el instalador lleva todo lo que se dibuja."""

import re
import sys
import unittest
from pathlib import Path

from PySide6.QtGui import QFontInfo, QFontMetricsF
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from calculadora_costes.theme import HIGH_CONTRAST, PALETTE, TYPE, prepare_application, stylesheet, typeface
from calculadora_costes.ui_widgets import tighten

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "calculadora_costes"
APP = QApplication.instance() or QApplication([])
prepare_application(APP)


def luminance(value):
    channels = [int(value[i:i+2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    return .2126 * red + .7152 * green + .0722 * blue


def contrast(first, second):
    dark, light = sorted((luminance(first), luminance(second)))
    return (light + .05) / (dark + .05)


class ThemeTests(unittest.TestCase):
    def test_stylesheet_resolves_every_colour_and_image(self):
        for high_contrast in (False, True):
            sheet = stylesheet(high_contrast)
            self.assertNotIn("@", sheet)
            for path in re.findall(r"url\(([^)]+)\)", sheet):
                self.assertTrue(Path(path).is_file(), path)

    def test_text_is_readable_on_its_background(self):
        pairs = [(ink, ground) for ink in ("ink", "text", "muted", "hint", "blue600", "ok", "bad") for ground in ("paper", "canvas")]
        pairs += [("paper", "blue600"), ("blue200", "blue600"), ("ok", "okSoft"), ("bad", "badSoft"), ("warn", "warnSoft"),
                  ("blue600", "blue100"), ("muted", "blue150"),
                  ("blue700", "blue150"), ("ink", "blue150"), ("bad", "blue150"), ("ok", "blue150")]
        for palette in (PALETTE, HIGH_CONTRAST):
            for ink, ground in pairs:
                with self.subTest(ink=ink, ground=ground):
                    self.assertGreaterEqual(contrast(palette[ink], palette[ground]), 4.5)

    def test_screens_do_not_write_their_own_colours(self):
        for path in [SOURCE / "ui.py", SOURCE / "ui_widgets.py", SOURCE / "theme.qss", *SOURCE.glob("*_ui.py")]:
            code = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            self.assertEqual(re.findall(r"#[0-9a-fA-F]{6}\b", code), [], path.name)

    def test_letters_come_from_the_type_scale(self):
        sheet = re.sub(r"/\*.*?\*/", "", (SOURCE / "theme.qss").read_text(encoding="utf-8"), flags=re.S)
        self.assertEqual(re.findall(r"font-(?:size|weight|family)[^;]*", sheet), [])
        self.assertLessEqual({size for _names, size, _spacing in TYPE.values()}, {14, 16, 20, 24, 28, 40})

    def test_amounts_line_up_because_every_digit_is_as_wide(self):
        for name in TYPE:
            with self.subTest(name=name):
                metrics = QFontMetricsF(typeface(name))
                widths = [metrics.horizontalAdvance(digit * 10) / 10 for digit in "0123456789"]
                # Las tablas usan «body». En la seminegrita pequeña de Windows, el 7 es 0,3 px más estrecho.
                self.assertLess(max(widths) - min(widths), .5 if name in ("captionStrong", "bodyStrong") else .01)

    @unittest.skipUnless(sys.platform == "win32" and APP.platformName() == "windows", "La letra es la de Windows")
    def test_windows_has_the_semibold_that_the_titles_ask_for(self):
        for name in ("captionStrong", "bodyStrong", "title", "total"):
            self.assertIn("Semibold", QFontInfo(typeface(name)).family())

    def test_narrow_windows_keep_the_inner_editor_of_a_dropdown(self):
        root = QWidget()
        box = QVBoxLayout(root)
        field, combo, title = QLineEdit(), QComboBox(), QLabel("Clientes")
        combo.setEditable(True)
        title.setProperty("role", "pageTitle")
        for control in (field, combo, title):
            box.addWidget(control)
        tighten(root, True)
        self.assertTrue(all(control.property("tight") for control in (field, combo, title)))
        self.assertIsNone(combo.lineEdit().property("tight"))
        tighten(root, False)
        self.assertFalse(field.property("tight"))

    def test_installer_includes_the_images_of_the_interface(self):
        installer = (ROOT / "scripts" / "crear_instalador.py").read_text(encoding="utf-8")
        used = {name for path in SOURCE.glob("*.py") for name in
                re.findall(r'"brand" / "([\w-]+\.png)"', path.read_text(encoding="utf-8"))}
        self.assertTrue(used)
        for name in used:
            self.assertTrue((ROOT / "assets" / "brand" / name).is_file(), name)
            self.assertIn(f'"assets/brand/{name}"', installer)


if __name__ == "__main__":
    unittest.main()
