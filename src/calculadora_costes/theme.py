"""Paleta de BJC Dovier y hoja de estilos de Qt. Todos los colores de la interfaz salen de aquí."""

import ctypes
import re
import sys
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette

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


# Dos pesos y seis tamaños. Qt no interpola los pesos de Segoe UI Variable: al pedir 550 o 650 daba la letra normal
# o la negrita. La seminegrita se pide por su nombre. El corte «Display» está dibujado para los tamaños grandes.
REGULAR = ("Segoe UI Variable Text", "Segoe UI")
STRONG = ("Segoe UI Variable Text Semibold", "Segoe UI Semibold")
DISPLAY = ("Segoe UI Variable Display Semibold", "Segoe UI Semibold")
TYPE = {
    "caption": (REGULAR, 14, 0), "captionStrong": (STRONG, 14, 0),
    "body": (REGULAR, 16, 0), "bodyStrong": (STRONG, 16, 0),
    "heading": (DISPLAY, 20, -.1), "figure": (DISPLAY, 24, -.2),
    "title": (DISPLAY, 28, -.3), "total": (DISPLAY, 40, -.8),
}


def color(name, alpha=255):
    value = QColor(PALETTE[name])
    value.setAlpha(alpha)
    return value


def typeface(name):
    """Letra de un nivel de TYPE para lo que se dibuja a mano. Las cifras ocupan lo mismo para cuadrar en columna."""
    families, size, spacing = TYPE[name]
    font = QFont(list(families))
    font.setPixelSize(size)
    font.setFeature(QFont.Tag("tnum"), 1)
    if spacing:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


def _type_rules():
    """Los niveles de TYPE en la hoja de estilos: «@title@» da familia, tamaño y espaciado. «@strong@», solo el peso."""
    family = lambda names: "font-family:" + ",".join(f'"{name}"' for name in names) + ";"
    rules = {name: f"{family(names)} font-size:{size}px; letter-spacing:{spacing}px;" for name, (names, size, spacing) in TYPE.items()}
    return dict(rules, strong=family(STRONG))


@lru_cache(maxsize=2)
def stylesheet(high_contrast=False):
    """Hoja de estilos con los colores y las rutas ya resueltos."""
    path = PROJECT_ROOT / "theme.qss" if getattr(sys, "frozen", False) else Path(__file__).with_name("theme.qss")
    values = dict(HIGH_CONTRAST if high_contrast else PALETTE, ASSETS=ASSETS.as_posix(), **_type_rules())
    # Un nombre desconocido debe fallar al arrancar, no dejar un control sin color ni letra.
    return re.sub(r"@(\w+)@", lambda match: values[match[1]], path.read_text(encoding="utf-8"))


def prepare_application(app):
    """Base neutra y clara para lo que Qt pinta por su cuenta: calendarios, avisos y menús."""
    app.setStyle("Fusion")
    font = typeface("body")
    app.setFont(font)
    for kind in ("QAbstractItemView", "QHeaderView", "QMenu", "QMessageBox"):
        app.setFont(font, kind)  # Windows les asigna otra letra, sin cifras de ancho fijo.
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
