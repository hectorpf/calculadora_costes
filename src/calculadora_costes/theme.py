"""Paleta de BJC Dovier y hoja de estilos de Qt. Todos los colores de la interfaz salen de aquí."""

import ctypes
import re
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

PROJECT_ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
ASSETS = PROJECT_ROOT / "assets"

# El azul 600 es el del sello del logo. El resto conserva su tono (OKLCH 263°) y cambia la luminosidad.
PALETTE = {
    "blue950": "#0B152A", "blue900": "#12244B", "blue800": "#19346D", "blue700": "#1F4087",
    "blue600": "#294E9B", "blue500": "#4068B9", "blue400": "#6B8ED2", "blue300": "#A0B8E5",
    "blue200": "#CAD8F3", "blue150": "#DBE5F7", "blue100": "#E8EFFB", "blue50": "#F4F7FD",
    "paper": "#FFFFFF",
    # Fondo de ondas. «canvas» es su punto más oscuro y sirve de referencia para el contraste.
    "canvas": "#CFDCF6", "mist": "#EFF4FD", "haze": "#D7E3F8",
    "ink": "#12244B", "text": "#3B4860", "muted": "#4F5B72", "hint": "#545F78",
    "line": "#DFE6F3", "edge": "#CAD8F3", "border": "#8795B0", "track": "#C3CEE2",
    "ok": "#0B6A4B", "okSoft": "#E3F4EC",
    "bad": "#A12B45", "badSoft": "#FBE9EC", "badMark": "#C2566E",
    "warn": "#8A5200", "warnSoft": "#FDF1DC",
}
# Con el contraste alto de Windows se refuerzan las líneas y se retiran los fondos teñidos.
HIGH_CONTRAST = dict(
    PALETTE, canvas="#FFFFFF", mist="#FFFFFF", haze="#FFFFFF", blue50="#FFFFFF", ink="#000000", text="#000000", muted="#1A2233", hint="#333D50",
    line="#5C6A85", edge="#5C6A85", border="#000000", track="#5C6A85", blue600="#1F4087", blue700="#12244B",
)


def color(name, alpha=255):
    value = QColor(PALETTE[name])
    value.setAlpha(alpha)
    return value


@lru_cache(maxsize=2)
def stylesheet(high_contrast=False):
    """Hoja de estilos con los colores y las rutas ya resueltos."""
    path = PROJECT_ROOT / "theme.qss" if getattr(sys, "frozen", False) else Path(__file__).with_name("theme.qss")
    values = dict(HIGH_CONTRAST if high_contrast else PALETTE, ASSETS=ASSETS.as_posix())
    # Un nombre desconocido debe fallar al arrancar, no dejar un control sin color.
    return re.sub(r"@(\w+)@", lambda match: values[match[1]], path.read_text(encoding="utf-8"))


def prepare_application(app):
    """Base neutra y clara para lo que Qt pinta por su cuenta: calendarios, avisos y menús."""
    app.setStyle("Fusion")
    # PySide libera los objetos intermedios: hay que conservar ambas referencias.
    hints = app.styleHints()
    access = hints.accessibility()
    if access.contrastPreference() == Qt.ContrastPreference.HighContrast:
        return
    hints.setColorScheme(Qt.ColorScheme.Light)
    palette = QPalette()
    for role, name in (("Window", "canvas"), ("Base", "paper"), ("AlternateBase", "blue50"), ("Button", "paper"),
                       ("WindowText", "ink"), ("Text", "ink"), ("ButtonText", "ink"), ("PlaceholderText", "hint"),
                       ("Highlight", "blue600"), ("HighlightedText", "paper"), ("Accent", "blue600"),
                       ("Link", "blue600"), ("ToolTipBase", "blue900"), ("ToolTipText", "paper")):
        palette.setColor(getattr(QPalette.ColorRole, role), color(name))
    for role in ("WindowText", "Text", "ButtonText"):
        palette.setColor(QPalette.ColorGroup.Disabled, getattr(QPalette.ColorRole, role), color("hint"))
    app.setPalette(palette)


def tint_title_bar(window):
    """Prolonga el fondo claro en la barra de título de Windows 11. Otras versiones la dejan igual."""
    if sys.platform != "win32":
        return
    try:
        for attribute, name in ((35, "blue100"), (36, "ink"), (34, "blue200")):
            value = color(name)
            data = ctypes.c_uint(value.red() | value.green() << 8 | value.blue() << 16)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(window.winId())), ctypes.c_uint(attribute), ctypes.byref(data), 4)
    except (AttributeError, OSError):
        pass
