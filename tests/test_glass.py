"""El cristal se puede quitar sin perder nada: sin OpenGL o con contraste alto quedan controles planos."""

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication, QVBoxLayout

from calculadora_costes import glass
from calculadora_costes.theme import ASSETS
from calculadora_costes.ui_widgets import Button, Card, Surface, button, card, segments

ROOT = Path(__file__).resolve().parents[1]


class GlassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_springs_reach_their_target_and_stop(self):
        for kind in (glass.SLIDE, glass.LIFT, glass.PRESS, glass.HOVER_X, glass.HOVER_Y, glass.LIGHT):
            spring, steps = glass.Spring(), 0
            while spring.step(300, kind, 1/60):
                steps += 1
                self.assertLess(steps, 180)
            self.assertEqual((spring.x, spring.v), (300.0, 0.0))

    def test_button_glass_stays_inside_its_room(self):
        lens = glass.button_lens(QPointF(80, 30), 150, 40, (3, 0), 1.15, 1.4, 1.4, (0, 0, 1, 0), .6)
        self.assertLessEqual(lens.half.x(), 78)
        self.assertLessEqual(lens.half.y(), 20)

    def test_lens_rests_as_the_flat_white_mark(self):
        lens = glass.travelling_lens(QPointF(100, 20), 180, 40, 0)
        self.assertEqual((lens.half.x(), lens.half.y(), lens.frost, lens.strength, lens.magnify), (90, 20, 1, 0, 0))
        self.assertEqual(lens.shadow[0], 0)

    def test_controls_stay_flat_without_opengl(self):
        window = Surface()
        control = button("Cancelar")
        QVBoxLayout(window).addWidget(control)
        window.show()
        self.app.processEvents()
        if glass.engine() is None:
            self.assertIsNone(control.layer)
            self.assertFalse(control.property("glass"))
        window.grab()
        window.close()

    def test_selection_mark_follows_the_checked_option(self):
        options = [button(text, role="segment") for text in ("Por cobrar", "Vencidas", "Todas")]
        for option in options:
            option.setCheckable(True)
        options[0].setChecked(True)
        track = segments(options)
        track.show()
        self.assertIs(track.current, options[0])
        options[0].setChecked(False)
        options[2].setChecked(True)
        self.assertIs(track.current, options[2])
        options[2].setChecked(False)
        self.app.processEvents()
        self.assertIsNone(track.current)
        self.assertEqual({option.face for option in options}, {None})
        track.close()

    def test_only_content_panels_are_painted_as_cards(self):
        for role in ("card", "sheet", "profit"):
            self.assertIsInstance(card(role), Card)
        for role in ("gain", "divider"):
            self.assertNotIsInstance(card(role), Card)
        self.assertEqual(Button.GLASS, ("secondary", "small"))

    def test_shader_keeps_its_licence_and_travels_with_the_installer(self):
        self.assertIn("MIT", (ASSETS / "glass" / "glass.frag").read_text(encoding="utf-8")[:400])
        self.assertIn("Bilal Abdullah Gürşen", (ASSETS / "glass" / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn('"assets/glass"', (ROOT / "scripts" / "crear_instalador.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
