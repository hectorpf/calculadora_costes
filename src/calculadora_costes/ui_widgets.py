"""Controles compartidos de la interfaz. El sello ondulado del logo es su firma visual."""

import math
import re
from functools import lru_cache
from html import escape

from PySide6.QtCore import (
    QByteArray, QEasingCurve, QModelIndex, QPointF, QPropertyAnimation, QRect, QRectF, QSize, Qt, QThread, QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap, QTextCharFormat
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
    QPushButton, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .theme import ASSETS, color, stylesheet, tint_title_bar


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
    progress.setTextVisible(False)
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


def animations_enabled(widget):
    return widget.isVisible() and QApplication.isEffectEnabled(Qt.UIEffect.UI_AnimateCombo)


def set_property(widget, name, value):
    """Cambia una propiedad de la hoja de estilos y repinta solo si es distinta."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def set_tone(widget, tone=""):
    """Tono del texto: «ok», «bad» o el habitual de su papel."""
    set_property(widget, "tone", tone)


def _svg_pixmap(name, tint, size, gap):
    source = (ASSETS / "icons" / f"{name}.svg").read_text(encoding="utf-8")
    renderer = QSvgRenderer(QByteArray(source.replace("currentColor", tint).encode()))
    pixmap = QPixmap((size + gap) * 3, size * 3)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, size*3, size*3))
    painter.end()
    pixmap.setDevicePixelRatio(3)
    return pixmap


@lru_cache(maxsize=128)
def icon(name, tint="blue600", size=20, gap=0, checked=None):
    """Rasteriza un SVG original de Tabler con un color de la paleta. «checked» colorea el estado marcado."""
    result = QIcon(_svg_pixmap(name, color(tint).name(), size, gap))
    result.addPixmap(_svg_pixmap(name, color("hint").name(), size, gap), QIcon.Mode.Disabled)
    if checked:
        result.addPixmap(_svg_pixmap(name, color(checked).name(), size, gap), QIcon.Mode.Normal, QIcon.State.On)
    return result


def seal_path(center, radius):
    """Contorno del sello del logo: diez ondas con una amplitud del 4,5 % del radio."""
    path = QPainterPath()
    for step in range(181):
        angle = math.tau * step / 180
        reach = radius * (1 + .045 * math.cos(10 * angle)) / 1.045
        point = QPointF(center.x() + reach * math.cos(angle), center.y() + reach * math.sin(angle))
        path.lineTo(point) if step else path.moveTo(point)
    path.closeSubpath()
    return path


def label(text="", role="", *, wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    return widget


class KeyboardFocus:
    """Muestra el contorno de foco al llegar con el teclado o por código, no al hacer clic."""
    def focusInEvent(self, event):
        super().focusInEvent(event)
        if event.reason() not in (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason):
            set_property(self, "keyboard", event.reason() != Qt.FocusReason.MouseFocusReason)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if event.reason() not in (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason):
            set_property(self, "keyboard", False)


class Button(KeyboardFocus, QPushButton):
    def setMenu(self, menu):
        # La hoja de estilos reserva sitio para la flecha del desplegable.
        super().setMenu(menu)
        set_property(self, "menu", bool(menu))


class CheckBox(KeyboardFocus, QCheckBox):
    def initStyleOption(self, option):
        # El foco se marca en la casilla, no con el recuadro de todo el renglón.
        super().initStyleOption(option)
        option.state &= ~QStyle.StateFlag.State_HasFocus


def button(text, command=None, *, symbol=None, role="secondary", size=18):
    widget = Button(text)
    widget.setProperty("role", role)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if symbol:
        gap = 7 if role == "nav" else 3
        tint = "paper" if role in ("primary", "nav") else "blue600"
        widget.setIcon(icon(symbol, tint, size, gap, "blue600" if role == "nav" else None))
        widget.setIconSize(QSize(size + gap, size))
    if command:
        widget.clicked.connect(command)
    return widget


def tighten(root, tight):
    """Versión estrecha de títulos, botones y desplegables para ventanas pequeñas."""
    for widget in root.findChildren(QPushButton) + root.findChildren(QComboBox) + root.findChildren(QLabel):
        if (widget.property("role") != "segment"
                and (not isinstance(widget, QLabel) or widget.property("role") == "pageTitle")):
            set_property(widget, "tight", tight)


def page_header(title, description, actions=()):
    """Título y acciones en la misma línea. La descripción ocupa todo el ancho debajo."""
    layout, line = QVBoxLayout(), QHBoxLayout()
    for part in (layout, line):
        part.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    line.setSpacing(8)
    line.addWidget(title, 1)
    for action in actions:
        line.addWidget(action)
    layout.addLayout(line)
    layout.addWidget(description)
    return layout


def card(role="card"):
    widget = QFrame()
    widget.setProperty("role", role)
    return widget


def segments(controls, *, tight=False):
    """Agrupa opciones excluyentes en un único control segmentado."""
    frame = card("segments")
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(3, 3, 3, 3)
    layout.setSpacing(2)
    for control in controls:
        control.setProperty("tight", tight)
        layout.addWidget(control, 1 if tight else 0)
    return frame


def tidy_form(form):
    """Etiquetas a la izquierda, centradas con su campo y con el mismo aire en todos los formularios."""
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(10)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    for position in range(form.rowCount()):
        item = form.itemAt(position, QFormLayout.ItemRole.LabelRole)
        if item and isinstance(item.widget(), QLabel) and item.widget().text():
            item.widget().setProperty("role", "field")
            item.widget().setMinimumHeight(40)
            item.widget().setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def calendar_popup(control):
    """Fecha española con calendario desplegable. El fin de semana se distingue sin usar el rojo de los avisos."""
    control.setCalendarPopup(True)
    control.setDisplayFormat("dd/MM/yyyy")
    weekend = QTextCharFormat()
    weekend.setForeground(color("hint"))
    for day in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday):
        control.calendarWidget().setWeekdayTextFormat(day, weekend)
    return control


def image_label(path, height):
    """Imagen a la altura indicada, nítida con cualquier escala de Windows."""
    widget = QLabel()
    pixmap = QPixmap(str(path)).scaledToHeight(height * 3, Qt.TransformationMode.SmoothTransformation)
    pixmap.setDevicePixelRatio(3)
    widget.setPixmap(pixmap)
    widget.setFixedSize(round(pixmap.width() / 3), height)
    return widget


class Surface(QWidget):
    """Ventana con el tema de la marca. Atiende el contraste alto de Windows también en marcha."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hints = QApplication.styleHints()
        self._access = self._hints.accessibility()
        self._contrast(self._access.contrastPreference())
        self._access.contrastPreferenceChanged.connect(self._contrast)

    def _contrast(self, preference):
        self.solid = preference == Qt.ContrastPreference.HighContrast
        self.setStyleSheet(stylesheet(self.solid))
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), color("paper" if self.solid else "canvas"))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.solid:
            tint_title_bar(self)


class Sidebar(QFrame):
    """Barra del azul del logo. La marca blanca acompaña a la sección activa."""
    def __init__(self):
        super().__init__()
        self.current = None
        self.lens = card("lens")
        self.lens.setParent(self)
        self.lens.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.lens.hide()
        self.slide = QPropertyAnimation(self.lens, b"geometry", self)
        self.slide.setDuration(170)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)

    def select(self, button, *, animate=True):
        move = self.current is not None and self.current != button
        self.current = button
        self.slide.stop()
        self.lens.show()
        self.lens.lower()
        if animate and move and animations_enabled(self) and not self.window().solid:
            self.slide.setStartValue(self.lens.geometry())
            self.slide.setEndValue(button.geometry())
            self.slide.start()
        else:
            self.lens.setGeometry(button.geometry())

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.fillRect(self.rect(), color("blue600"))
            if not self.window().solid:
                p.fillPath(seal_path(QPointF(self.width() * .92, self.height() - 62), 150), color("blue700", 105))


class StepSeal(QWidget):
    """Número de paso dentro del sello. Al completarse, se rellena y muestra una marca."""
    def __init__(self, number, *, inverse=False):
        super().__init__()
        self.number, self.inverse, self.done = number, inverse, False
        self.setFixedSize(30, 30)
        self.setAccessibleName(f"Paso {number}")

    def set_done(self, done):
        if done != self.done:
            self.done = done
            self.setAccessibleName(f"Paso {self.number}" + (", completado" if done else ""))
            self.update()

    def paintEvent(self, event):
        fill, mark = (("paper", "blue600") if self.inverse else ("blue600", "paper") if self.done
                      else ("blue150", "blue600"))
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.fillPath(seal_path(QPointF(15, 15), 14.5), color(fill))
            if self.done:
                p.setPen(QPen(color(mark), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPolyline([QPointF(10.2, 15.4), QPointF(13.7, 18.9), QPointF(20, 11.7)])
            else:
                font = QFont(self.font())
                font.setPixelSize(15)
                font.setWeight(QFont.Weight.Bold)
                p.setFont(font)
                p.setPen(color(mark))
                p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self.number))


class PriceHeader(QFrame):
    """Cabecera azul del precio. El sello queda en sombra y se estampa al guardar el presupuesto."""
    def __init__(self):
        super().__init__()
        self.ink = 0.0
        self.stamped = False
        self.seal = QPixmap(str(ASSETS / "brand" / "sello-blanco.png"))
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(260)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.valueChanged.connect(self._ink)

    def _ink(self, value):
        self.ink = float(value)
        self.update()

    def stamp(self, stamped):
        if stamped == self.stamped:
            return
        self.stamped = stamped
        self.motion.stop()
        if stamped and animations_enabled(self) and not self.window().solid:
            self.motion.setStartValue(0.0)
            self.motion.setEndValue(1.0)
            self.motion.start()
        else:
            self._ink(float(stamped))

    def paintEvent(self, event):
        shape = QPainterPath()
        # Solo se redondean las esquinas superiores: la inferior continúa en el desglose.
        shape.addRoundedRect(QRectF(self.rect()).adjusted(0, 0, 0, 20), 13, 13)
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            p.setClipRect(self.rect())
            p.fillPath(shape, color("blue600"))
            size = min(58, self.height() - 16)
            center = QPointF(self.width() - size/2 - 13, 10 + size/2)
            if self.ink < 1:
                p.setOpacity(1 - self.ink)
                p.fillPath(seal_path(center, size/2), color("blue500", 120))
            if self.ink > 0:
                scale = size * (1.35 - .35 * self.ink)
                p.setOpacity(self.ink)
                p.drawPixmap(QRectF(center.x()-scale/2, center.y()-scale/2, scale, scale), self.seal,
                             QRectF(self.seal.rect()))


class Stats(QWidget):
    """Cifras de apoyo en una fila: etiqueta pequeña y valor debajo."""
    def __init__(self):
        super().__init__()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(30)
        self.row.addStretch()
        self.cells = []

    def set_values(self, values):
        while len(self.cells) < len(values):
            holder = QWidget()
            pair = QVBoxLayout(holder)
            pair.setContentsMargins(0, 0, 0, 0)
            pair.setSpacing(0)
            caption, value = label("", "statCaption"), label("", "statValue")
            pair.addWidget(caption)
            pair.addWidget(value)
            self.row.insertWidget(len(self.cells), holder)
            self.cells.append((holder, caption, value))
        for index, (holder, caption, value) in enumerate(self.cells):
            holder.setVisible(index < len(values))
            if index < len(values):
                caption.setText(values[index][0])
                value.setText(values[index][1])
                set_tone(value, values[index][2] if len(values[index]) > 2 else "")


class EmptyState(QWidget):
    """Mensaje de tabla vacía. La primera frase es el titular y el resto explica qué hacer."""
    def __init__(self, symbol, text=""):
        super().__init__()
        self.symbol = symbol
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 8, 24, 8)
        layout.setSpacing(4)
        layout.addStretch()
        self.space = QWidget()
        self.space.setFixedHeight(66)
        self.title, self.detail = label("", "emptyTitle", wrap=True), label("", "muted", wrap=True)
        layout.addWidget(self.space)
        for part in (self.title, self.detail):
            part.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(part)
        layout.addStretch()
        self.setText(text)

    def setText(self, text):
        self._text = text
        title, detail = (re.split(r"(?<=\.)\s+", text, maxsplit=1) + [""])[:2]
        self.title.setText(title.rstrip("."))
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))

    def text(self):
        return self._text

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.space.setVisible(self.height() >= 150)

    def paintEvent(self, event):
        if self.space.isVisible():
            center = QPointF(self.space.geometry().center()) - QPointF(0, 2)
            with QPainter(self) as p:
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.fillPath(seal_path(center, 28), color("blue100"))
                icon(self.symbol, "blue600", 24).paint(p, QRect(round(center.x())-12, round(center.y())-12, 24, 24))


# Cada estado lleva su texto. El color solo lo refuerza.
TONES = {
    **dict.fromkeys(("Cobrada", "Pagado", "Activo", "Sí", "Nuevo", "Creado", "Actualizado", "Vigente"), "ok"),
    **dict.fromkeys(("Vencida", "Vencido", "Revisar"), "bad"),
    **dict.fromkeys(("Cobro parcial", "Parcial", "Actualizar", "Cambio"), "warn"),
    **dict.fromkeys(("Por cobrar", "Pendiente", "Previsto"), "info"),
}
PILLS = {"ok": ("ok", "okSoft"), "bad": ("bad", "badSoft"), "warn": ("warn", "warnSoft"),
         "info": ("blue600", "blue100"), "off": ("muted", "blue50")}


class RowDelegate(QStyledItemDelegate):
    """Fila completa con separador fino, selección azul y estados en una etiqueta de color."""
    def paint(self, painter, option, index):
        table = self.parent()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        fill = "blue100" if selected else "blue50" if index.row() == table.hovered else None
        if fill:
            painter.fillRect(option.rect, color(fill))
        painter.fillRect(QRect(option.rect.left(), option.rect.bottom(), option.rect.width(), 1), color("line"))
        if selected and index.column() == table.first_column():
            painter.fillRect(QRect(option.rect.left(), option.rect.top(), 3, option.rect.height()), color("blue600"))
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        if text and table.indexWidget(index) is None:
            area = option.rect.adjusted(10, 0, -10, 0)
            if index.column() == table.status_column:
                self._pill(painter, option, area, text)
            else:
                brush = index.data(Qt.ItemDataRole.ForegroundRole)
                painter.setPen(brush.color() if brush else color("ink"))
                font = QFont(option.font)
                if index.column() == table.strong_column:
                    font.setWeight(QFont.Weight.DemiBold)
                alignment = Qt.AlignmentFlag(index.data(Qt.ItemDataRole.TextAlignmentRole) or Qt.AlignmentFlag.AlignVCenter)
                if alignment & Qt.AlignmentFlag.AlignRight:
                    # Una cifra cortada se lee mal: antes de recortarla se reduce la letra.
                    area, size = option.rect.adjusted(3, 0, -10, 0), 15
                    while size > 12 and QFontMetrics(font).horizontalAdvance(text) > area.width():
                        size -= 1
                        font.setPixelSize(size)
                painter.setFont(font)
                painter.drawText(area, alignment,
                                 QFontMetrics(font).elidedText(text.replace("\n", " "), Qt.TextElideMode.ElideRight, area.width()))
        painter.restore()

    def _pill(self, painter, option, area, text):
        ink, soft = PILLS[TONES.get(text, "off")]
        font = QFont(option.font)
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.DemiBold)
        width = min(area.width(), QFontMetrics(font).horizontalAdvance(text) + 18)
        height = min(24, area.height() - 6)
        shape = QRectF(area.left(), area.center().y() - height/2 + .5, width, height)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(color("track"), 1) if ink == "muted" else Qt.PenStyle.NoPen)
        painter.setBrush(color(soft))
        painter.drawRoundedRect(shape, height/2, height/2)
        painter.setFont(font)
        painter.setPen(color(ink))
        painter.drawText(shape, Qt.AlignmentFlag.AlignCenter, text)


class DataTable(KeyboardFocus, QTableWidget):
    def __init__(self, columns, *, stretch=0, header_height=36, status=None, strong=None):
        super().__init__(0, len(columns))
        self.status_column, self.strong_column, self.hovered = status, strong, -1
        self.setHorizontalHeaderLabels([text for text, _ in columns])
        self.setProperty("role", "dataTable")
        self.setItemDelegate(RowDelegate(self))
        self.setMouseTracking(True)
        self.entered.connect(self._hover)
        self.verticalHeader().hide()
        self.verticalHeader().setMinimumSectionSize(24)
        self.verticalHeader().setDefaultSectionSize(42)
        self.horizontalHeader().setFixedHeight(header_height)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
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

    def set_empty(self, symbol, text=""):
        self.empty_view = EmptyState(symbol, text)
        self.empty_view.setParent(self.viewport())
        return self.empty_view

    def first_column(self):
        return next((i for i in range(self.columnCount()) if not self.isColumnHidden(i)), 0)

    def _hover(self, index=QModelIndex()):
        row = index.row() if self.selectionMode() != QAbstractItemView.SelectionMode.NoSelection else -1
        if row != self.hovered:
            self.hovered = row
            self.viewport().update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hover()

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
