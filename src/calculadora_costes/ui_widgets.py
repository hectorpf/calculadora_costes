"""Controles de presentación y recursos de la interfaz de escritorio."""

from functools import lru_cache
from html import escape
from pathlib import Path
import sys

from PySide6.QtCore import QByteArray, QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QThread, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFrame, QGraphicsDropShadowEffect, QHeaderView, QLabel, QPushButton,
    QDialog, QProgressBar, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

PROJECT_ROOT = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
ASSETS = PROJECT_ROOT / "assets"


def run_task(parent, caption, operation):
    """Espera una operación de archivos en un hilo sin bloquear el repintado de la ventana."""
    class Worker(QThread):
        error = None

        def run(self):
            try:
                self.result = operation()
            except Exception as exc:
                self.error = exc

    class Progress(QDialog):
        def reject(self):
            # Una importación no se cancela a mitad de la transacción.
            pass

    dialog = Progress(parent)
    dialog.setWindowTitle("BJC DOVIER")
    dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
    dialog.setMinimumWidth(365)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(20, 20, 20, 20)
    layout.addWidget(label(caption, "field"))
    progress = QProgressBar()
    progress.setRange(0, 0)
    progress.setMaximumHeight(12)
    layout.addWidget(progress)
    worker = Worker()
    worker.finished.connect(dialog.accept)
    QTimer.singleShot(0, worker.start)
    dialog.exec()
    worker.wait()
    dialog.deleteLater()
    if worker.error:
        raise RuntimeError(str(worker.error)) from worker.error
    return worker.result


@lru_cache(maxsize=128)
def icon(name, color="#135DB2", size=20, gap=0):
    """Rasteriza un SVG original de Tabler con el color y la densidad adecuados."""
    source = (ASSETS / "icons" / f"{name}.svg").read_text(encoding="utf-8")
    renderer = QSvgRenderer(QByteArray(source.replace("currentColor", color).encode()))
    pixmap = QPixmap((size + gap) * 3, size * 3)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, size*3, size*3))
    painter.end()
    pixmap.setDevicePixelRatio(3)
    return QIcon(pixmap)


def label(text="", role="", *, wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


def button(text, command=None, *, symbol=None, role="secondary", size=18):
    widget = QPushButton(text)
    widget.setProperty("role", role)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if symbol:
        gap = 6 if role == "nav" else 3
        widget.setIcon(icon(symbol, "#FFFFFF" if role == "primary" else "#11599f", size, gap))
        widget.setIconSize(QSize(size + gap, size))
    if command:
        widget.clicked.connect(command)
    if role == "primary":
        shadow = QGraphicsDropShadowEffect(widget)
        shadow.setOffset(0, 3)
        shadow.setBlurRadius(9)
        shadow.setColor(QColor(12, 72, 152, 65))
        widget.setGraphicsEffect(shadow)
    return widget


def card(role="card"):
    widget = QFrame()
    widget.setProperty("role", role)
    return widget


def image_label(path, width, height):
    widget = QLabel()
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    widget.setFixedSize(width, height)
    pixmap = QPixmap(str(path))
    scaled = pixmap.scaled(width * 3, height * 3, Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    scaled.setDevicePixelRatio(3)
    widget.setPixmap(scaled)
    return widget


class Surface(QWidget):
    """Fondo propio. El cristal toma muestras de esta ventana, nunca del escritorio."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._background = QPixmap()
        self._diffuse = QPixmap()
        self._hints = QApplication.styleHints()
        self._access = self._hints.accessibility()
        self.solid = self._access.contrastPreference() == Qt.ContrastPreference.HighContrast
        self._access.contrastPreferenceChanged.connect(self._contrast)

    def _contrast(self, preference):
        self.solid = preference == Qt.ContrastPreference.HighContrast
        self.update()
        for panel in self.findChildren(GlassPanel):
            panel.update()

    def background(self, diffuse=False):
        if self._background.size() != self.size():
            self._background = QPixmap(self.size())
            p = QPainter(self._background)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(self.width() / 1200, self.height() / 750)
            bounds = QRectF(0, 0, 1200, 750)
            sky = QLinearGradient(0, 0, 1090, 750)
            for position, color in [(0, "#77b7fc"), (.30, "#e5f4ff"), (.63, "#e7ebff"), (1, "#b2e9fc")]:
                sky.setColorAt(position, color)
            p.fillRect(bounds, sky)
            for x, y, radius, color in [(875, -60, 470, "#fff1ea"), (1250, 8, 380, "#bba7f9"),
                                        (165, 700, 500, "#9cece4"), (1100, 510, 365, "#73c7ff")]:
                light = QRadialGradient(x, y, radius)
                light.setColorAt(0, QColor(color))
                light.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillRect(bounds, light)
            # Los pliegues se refractan en los cantos, sin texturas externas ni animación en reposo.
            for start, curve, colors in [
                (275, (135, 301, 224, 18, 739, -50), ("#3083f8", "#8cc3ff", "#ebfaff")),
                (445, (31, 306, 340, 49, 1030, -50), ("#40d4ef", "#a8ecfa", "#ffe4f9")),
                (652, (410, 128, 750, 990, 1220, 70), ("#988af9", "#93abfa", "#4e9ffa")),
                (861, (228, 366, 789, 1010, 1220, 371), ("#f4cbff", "#a29eee", "#2c82ed")),
            ]:
                wave = QPainterPath(QPointF(-5, start))
                wave.cubicTo(*curve)
                if curve[-1] < 0:
                    wave.lineTo(1220, curve[-1])
                wave.lineTo(1220, 1030)
                wave.lineTo(-5, 1030)
                wave.closeSubpath()
                fill = QLinearGradient(0, start, 1010, 250)
                for i, color in enumerate(colors):
                    fill.setColorAt(i/2, QColor(color))
                p.setOpacity(.52)
                p.fillPath(wave, fill)
                p.setPen(QPen(QColor(255, 255, 255, 170), 1.3))
                p.drawPath(wave)
            p.end()
            self._diffuse = self._background.scaled(max(2, self.width()//32), max(2, self.height()//32),
                                                    Qt.AspectRatioMode.IgnoreAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation)
        return self._diffuse if diffuse else self._background

    def paintEvent(self, event):
        with QPainter(self) as p:
            if self.solid:
                p.fillRect(self.rect(), QColor("#e6edf5"))
            else:
                p.drawPixmap(0, 0, self.background())
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                # La sombra cae sobre el fondo, nunca sobre los controles o el texto.
                for panel in self.findChildren(GlassPanel):
                    if not panel.isVisible():
                        continue
                    pos = panel.mapTo(self, QPoint(0, 4))
                    bounds = QRectF(pos.x(), pos.y(), panel.width(), panel.height())
                    for width, alpha in ((20, 6), (13, 9), (7, 12), (3, 18)):
                        p.setPen(QPen(QColor(23, 55, 121, alpha), width))
                        p.drawRoundedRect(bounds, 23, 23)


class GlassPanel(QFrame):
    """Vidrio satinado con dispersión interior y un borde de mayor aumento."""
    def __init__(self, *, navigation=False):
        super().__init__()
        self.navigation = navigation
        self.shine = None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        if navigation:
            self.lens = card("lens")
            self.lens.setParent(self)
            self.lens.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.lens.hide()
            self.slide = QPropertyAnimation(self.lens, b"geometry", self)
            self.slide.setDuration(190)
            self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.current = None

    def event(self, event):
        if event.type() in (QEvent.Type.HoverMove, QEvent.Type.HoverLeave) and not self.window().solid:
            self.shine = None if event.type() == QEvent.Type.HoverLeave else event.position()
            self.update()
        return super().event(event)

    def select(self, button, *, animate=True):
        move = self.current is not None and self.current != button
        self.current = button
        self.slide.stop()
        self.lens.show()
        self.lens.lower()
        if (animate and move and self.isVisible() and not self.window().solid
                and QApplication.isEffectEnabled(Qt.UIEffect.UI_AnimateCombo)):
            self.slide.setStartValue(self.lens.geometry())
            self.slide.setEndValue(button.geometry())
            self.slide.start()
        else:
            self.lens.setGeometry(button.geometry())

    def paintEvent(self, event):
        window = self.window()
        bounds = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            if window.solid:
                p.setBrush(QColor("white"))
                p.setPen(QColor("#5c7290"))
                p.drawRoundedRect(bounds, 23, 23)
                return
            origin = self.mapTo(window, QPoint())
            clip = QPainterPath()
            clip.addRoundedRect(bounds, 23, 23)
            p.setClipPath(clip)
            # Dos muestras amplificadas forman el bisel y una muestra reducida dispersa el fondo.
            for inset, shift in ((0, 14), (2, 6), (4, 0)):
                if inset:
                    inner = QPainterPath()
                    inner.addRoundedRect(bounds.adjusted(inset, inset, -inset, -inset), 23-inset, 23-inset)
                    p.setClipPath(inner)
                p.drawPixmap(-origin.x()-shift, -origin.y()-shift, window.width()+2*shift,
                             window.height()+2*shift, window.background(diffuse=not shift))
            p.setClipPath(clip)
            light = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
            opacity = 133 if self.navigation else 177
            for at, delta in [(0, 50), (.46, 8), (.74, -12), (1, 14)]:
                light.setColorAt(at, QColor(255, 255, 255, opacity + delta))
            p.fillRect(bounds, light)
            for center, radius, alpha in ((bounds.topLeft(), 130, 120), (bounds.bottomRight(), 110, 82)):
                shine = QRadialGradient(center, radius)
                shine.setColorAt(0, QColor(255, 255, 255, alpha))
                shine.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillRect(bounds, shine)
            p.setClipping(False)
            rim = QLinearGradient(bounds.topLeft(), bounds.bottomRight())
            for at, alpha in [(0, 255), (.32, 100), (.62, 235), (.85, 100), (1, 245)]:
                rim.setColorAt(at, QColor(255, 255, 255, alpha))
            p.setPen(QPen(rim, 2))
            p.drawPath(clip)
            p.setPen(QPen(QColor(56, 90, 150, 32), 1.2))
            p.drawRoundedRect(bounds.adjusted(.9, .9, -.9, -.9), 22, 22)
            if self.shine is not None:
                light = QRadialGradient(self.shine, 145)
                light.setColorAt(0, QColor(255, 255, 255, 75))
                light.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillPath(clip, light)
                light.setColorAt(0, QColor(255, 255, 255, 247))
                p.setPen(QPen(light, 3.5))
                p.drawPath(clip)


class DataTable(QTableWidget):
    def __init__(self, columns, *, stretch=0, header_height=32):
        super().__init__(0, len(columns))
        self.setHorizontalHeaderLabels([text for text, _ in columns])
        self.setProperty("role", "dataTable")
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(39)
        self.horizontalHeader().setFixedHeight(max(34, header_height))
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.setShowGrid(False)
        self.setCornerButtonEnabled(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.empty_view = None
        for column, (_, width) in enumerate(columns):
            self.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(column, width)
        self.horizontalHeader().setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)

    def fill(self, rows, identifiers, *, numeric=()):
        self.setUpdatesEnabled(False)
        self.setCurrentCell(-1, -1)
        for column in numeric:
            self.horizontalHeaderItem(column).setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setRowCount(len(rows))
        for row, values in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip("<qt>" + escape(str(value)).replace("\n", "<br>") + "</qt>")
                item.setData(Qt.ItemDataRole.UserRole, identifiers[row])
                item.setTextAlignment((Qt.AlignmentFlag.AlignRight if column in numeric else Qt.AlignmentFlag.AlignLeft)
                                      | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(row, column, item)
        if self.empty_view:
            self.empty_view.setVisible(not rows)
        self.setUpdatesEnabled(True)

    def selected_id(self):
        row = self.currentRow()
        item = self.item(row, 0) if row >= 0 else None
        return item.data(Qt.ItemDataRole.UserRole) if item and item.isSelected() else None

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.selected_id() is not None:
            self.doubleClicked.emit(self.currentIndex())
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.empty_view:
            self.empty_view.setGeometry(self.viewport().rect())
