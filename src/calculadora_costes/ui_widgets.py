"""Controles compartidos de la interfaz. Los mandos son de cristal y el contenido va sobre paneles planos."""

import math
import re
from functools import lru_cache
from html import escape

from PySide6.QtCore import (
    QByteArray, QEasingCurve, QEvent, QMargins, QModelIndex, QPoint, QPointF, QRect, QRectF, QSize, Qt, QThread,
    QTimer, QVariantAnimation,
)
from PySide6.QtGui import (
    QAction, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRegion,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QProgressBar, QPushButton, QScrollArea, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import glass
from .theme import ASSETS, color, stylesheet, tint_title_bar, typeface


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


def high_contrast():
    # PySide libera los objetos intermedios: hay que conservarlos hasta leer el valor.
    hints = QApplication.styleHints()
    access = hints.accessibility()
    return access.contrastPreference() == Qt.ContrastPreference.HighContrast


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


def ground(widget, area, ratio):
    """Lo que hay detrás de un control, en coordenadas de su ventana: el fondo y los paneles que lo contienen."""
    chain, node = [], widget.parentWidget()
    while node:
        chain.append(node)
        node = None if node.isWindow() else node.parentWidget()
    image = glass.canvas(area.size(), ratio, color("paper"))
    with QPainter(image) as p:
        for node in reversed(chain):
            if hasattr(node, "paint_ground"):
                p.save()
                p.translate(node.mapTo(chain[-1], QPoint()) - area.topLeft())
                node.paint_ground(p)
                p.restore()
    return image


class GlassLayer(QWidget):
    """Cristal de un botón o de un selector. Va justo detrás y sobresale lo que piden la sombra y el movimiento."""
    PAD = QMargins(10, 8, 10, 14)

    def __init__(self, button):
        super().__init__(button.parentWidget())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.button, self.image, self.key, self.back = button, None, None, None
        self.hovered = self.pressed = False
        self.point = QPointF()
        self.press, self.grow_x, self.grow_y, self.light = (glass.Spring() for _ in range(4))
        # Al estirar la ventana se aprovecha el último dibujo y se rehace cuando se detiene.
        self.late = QTimer(self, singleShot=True, interval=90)
        self.late.timeout.connect(self._refresh)
        self.place()

    def place(self):
        self.setGeometry(self.button.geometry().marginsAdded(self.PAD).intersected(self.parentWidget().rect()))
        self.stackUnder(self.button)

    def react(self, *, hovered=None, pressed=None, point=None):
        if hovered is not None:
            self.hovered = hovered
        if pressed is not None:
            self.pressed = pressed
        if point is not None:
            self.point = point - QPointF(self.button.rect().center())
        if animations_enabled(self):
            glass.clock().run(self._step)

    def _step(self, dt):
        if not self.isVisible():
            for spring in (self.press, self.grow_x, self.grow_y, self.light):
                spring.x = spring.v = 0.0
            self.key = None
            return False
        moving = [self.press.step(self.pressed, glass.PRESS, dt), self.grow_x.step(self.hovered, glass.HOVER_X, dt),
                  self.grow_y.step(self.hovered, glass.HOVER_Y, dt), self.light.step(self.pressed, glass.LIGHT, dt)]
        self._draw(keep=any(moving))
        self.update()
        return any(moving)

    def _checked(self):
        return isinstance(self.button, QPushButton) and self.button.isChecked()

    def _place_key(self):
        """De qué depende el dibujo: su propia forma y el sitio que ocupa en la ventana."""
        window = self.window()
        return ((self.size().toTuple(), self.devicePixelRatioF(), self._checked()),
                (self.mapTo(window, QPoint()).toTuple(), window.size().toTuple()))

    def _refresh(self):
        self.key = None
        self.update()

    def _draw(self, keep=False):
        engine, ratio, button = glass.engine(), self.devicePixelRatioF(), self.button
        key = self._place_key()
        if key != self.key or not self.back:
            self._forget()
            place = QRect(self.mapTo(self.window(), QPoint()), self.size())
            self.key, self.back = key, engine.texture(ground(button, place, ratio))
        w, h, corner = button.width(), button.height(), button.pos() - self.pos()
        room = (max(0, min(corner.x(), self.width() - corner.x() - w) - 1), max(0, min(corner.y(), self.height() - corner.y() - h) - 1))
        lens = glass.button_lens(QPointF(corner.x() + w/2, corner.y() + h/2), w, h, room, self.press.x, self.grow_x.x,
                                 self.grow_y.x, (self.point.x(), self.point.y(), glass.clamp(.9 * w, 36, 180), .3 * self.light.x),
                                 .85 if self._checked() else .66)
        area = QRect(0, 0, self.back.width(), self.back.height())
        self.image = engine.draw(lens, self.back, None, area, ratio, color("blue150" if self._checked() else "blue50"))
        if not keep:
            self._forget()

    def _forget(self):
        if self.back:
            glass.engine().release(self.back)
            self.back = None

    def paintEvent(self, event):
        key = self._place_key()
        if self.image is None or self.key is None or key[0] != self.key[0]:
            self._draw()
        elif key != self.key:
            self.late.start()
        with QPainter(self) as p:
            p.setOpacity(1 if self.button.isEnabled() else .5)
            p.drawImage(QPointF(), self.image)


class Glassy:
    """Control con una capa de cristal detrás, que se pone y se quita según el equipo y el contraste de Windows."""
    layer = None

    def wants_glass(self):
        return True

    def refresh_glass(self):
        wanted = self.wants_glass() and not high_contrast() and glass.engine() is not None
        if wanted and not self.layer and self.parentWidget():
            self.layer = GlassLayer(self)
        elif not wanted and self.layer:
            self._drop_layer()
        set_property(self, "glass", bool(self.layer))
        if self.layer:
            self.layer.place()
            self.layer.setVisible(self.isVisible())

    def _drop_layer(self):
        layer, self.layer = self.layer, None
        glass.clock().drop(layer._step)
        layer.hide()
        layer.deleteLater()

    def event(self, event):
        kind = event.type()
        if self.layer:
            if kind == QEvent.Type.ParentAboutToChange:
                self._drop_layer()
            elif kind == QEvent.Type.Hide:
                self.layer.hide()
            elif kind == QEvent.Type.Enter:
                self.layer.react(hovered=self.isEnabled())
            elif kind == QEvent.Type.Leave:
                self.layer.react(hovered=False)
            elif kind == QEvent.Type.EnabledChange:
                self.layer.react(hovered=self.isEnabled() and self.underMouse(), pressed=False)
                self.layer.update()
        result = super().event(event)
        if kind == QEvent.Type.Show:
            self.refresh_glass()
        elif self.layer and kind in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.ZOrderChange):
            self.layer.place()
        return result


class Arrow:
    """Flecha de lo que despliega algo. Gira al abrirlo."""
    turned, opened = None, False

    def turn(self, opened):
        self.turned, self.opened = self.turned or glass.Spring(), opened
        if animations_enabled(self):
            glass.clock().run(self._turn)
        else:
            self.turned.x = float(opened)
            self.update()

    def _turn(self, dt):
        moving = self.turned.step(self.opened, (20, .7), dt)
        self.update()
        return moving and self.isVisible()

    def paint_arrow(self, p, x):
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(x, self.height() / 2)
        p.rotate(180 * (self.turned.x if self.turned else 0))
        icon("chevron-down", "blue600" if self.isEnabled() else "hint", 16).paint(p, QRect(-8, -8, 16, 16))
        p.restore()


class Button(KeyboardFocus, Glassy, Arrow, QPushButton):
    """Botón de la aplicación. Los secundarios son de cristal; el principal es una cápsula azul."""
    GLASS = ("secondary", "small")
    # Durante el viaje de la lente, un rótulo se pinta como elegido o sin elegir con independencia de su estado.
    face = None

    def setMenu(self, menu):
        # La hoja de estilos reserva sitio para la flecha del desplegable.
        from .popups import MenuSkin
        super().setMenu(menu)
        self.skin = MenuSkin(menu, self)
        set_property(self, "menu", True)

    def initStyleOption(self, option):
        super().initStyleOption(option)
        if self.face is not None:
            option.state &= ~(QStyle.StateFlag.State_On | QStyle.StateFlag.State_Off)
            option.state |= QStyle.StateFlag.State_On if self.face else QStyle.StateFlag.State_Off

    def wants_glass(self):
        return self.property("role") in self.GLASS

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.menu():
            with QPainter(self) as p:
                self.paint_arrow(p, self.width() - 21)

    def mousePressEvent(self, event):
        if self.layer and event.button() == Qt.MouseButton.LeftButton:
            self.layer.react(pressed=True, point=event.position())
        super().mousePressEvent(event)
        if self.layer and not self.isDown():
            self.layer.react(pressed=False)

    def mouseReleaseEvent(self, event):
        if self.layer:
            self.layer.react(pressed=False)
        super().mouseReleaseEvent(event)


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
        tint = "paper" if role == "primary" else "muted" if role == "nav" else "blue600"
        widget.setIcon(icon(symbol, tint, size, gap, "blue600" if role == "nav" else None))
        widget.setIconSize(QSize(size + gap, size))
    if command:
        widget.clicked.connect(command)
    return widget


def tighten(root, tight):
    """Versión estrecha de títulos, botones y campos para ventanas pequeñas."""
    # El editor interno de un desplegable o de un selector de número ya toma la letra de su control.
    fields = [edit for edit in root.findChildren(QLineEdit) if not isinstance(edit.parent(), (QComboBox, QAbstractSpinBox))]
    for widget in root.findChildren(QPushButton) + root.findChildren(QComboBox) + fields + root.findChildren(QLabel):
        if (widget.property("role") != "segment"
                and (not isinstance(widget, QLabel) or widget.property("role") == "pageTitle")):
            set_property(widget, "tight", tight)


def page_header(title, description, actions=()):
    """Título y acciones en la misma línea. La descripción ocupa todo el ancho debajo."""
    layout, line = QVBoxLayout(), QHBoxLayout()
    for part in (layout, line):
        part.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    line.setSpacing(10)
    line.addWidget(title, 1)
    for action in actions:
        line.addWidget(action)
    layout.addLayout(line)
    layout.addWidget(description)
    return layout


RADIUS = 20


@lru_cache(maxsize=4)
def _shadow(ratio):
    """Sombra azulada de un panel, hueca por dentro. Se estira por el centro de cada lado."""
    reach, side = 34, 2 * (34 + RADIUS + 14)
    image = glass.canvas(QSize(side, side), ratio)
    with QPainter(image) as p:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        body = QRectF(reach, reach, side - 2*reach, side - 2*reach)
        for step in range(24, -24, -1):
            # Perfil de un desenfoque gaussiano de 30 px con un 8 % de fuerza.
            p.setBrush(color("blue900", round(20 * .5 * math.erfc(step / 15 / math.sqrt(2)))))
            shape = body.adjusted(-step, -step, step, step)
            p.drawRoundedRect(shape, max(1, RADIUS + step), max(1, RADIUS + step))
        p.setBrush(Qt.GlobalColor.transparent)
        # El panel se dibuja 10 px por encima de su sombra.
        p.drawRoundedRect(body.translated(0, -10), RADIUS, RADIUS)
    return QPixmap.fromImage(image), reach


def paint_shadow(p, rect):
    pixmap, reach = _shadow(p.device().devicePixelRatioF())
    corner, side = reach + RADIUS + 12, pixmap.deviceIndependentSize().width()
    outer = QRectF(rect).adjusted(-reach, 10 - reach, reach, 10 + reach)
    if outer.width() < 2*corner or outer.height() < 2*corner:
        return
    ratio = pixmap.devicePixelRatio()
    xs, ys = ((0, corner, start + size - corner, start + size) for start, size in ((0, outer.width()), (0, outer.height())))
    cuts = 0, corner, side - corner, side
    for i in range(3):
        for j in range(3):
            if i != 1 or j != 1:
                p.drawPixmap(QRectF(outer.x() + xs[i], outer.y() + ys[j], xs[i+1] - xs[i], ys[j+1] - ys[j]), pixmap,
                             QRectF(cuts[i]*ratio, cuts[j]*ratio, (cuts[i+1] - cuts[i])*ratio, (cuts[j+1] - cuts[j])*ratio))


class Card(QFrame):
    """Panel plano y translúcido. El cristal queda para los mandos; el contenido se lee sobre blanco."""
    def paint_ground(self, p):
        floating = isinstance(self.window(), Surface) and not self.window().solid
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(color("paper", 230) if floating else color("border" if high_contrast() else "line"), 1))
        p.setBrush(color("paper", 214 if floating else 255))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), RADIUS - .5, RADIUS - .5)

    def paintEvent(self, event):
        with QPainter(self) as p:
            self.paint_ground(p)

    def event(self, event):
        # La sombra la pinta la ventana: hay que avisarla cuando el panel cambia de sitio.
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide):
            if isinstance(self.window(), Surface):
                self.window().update()
        return super().event(event)


def card(role="card"):
    widget = Card() if role in ("card", "sheet", "profit") else QFrame()
    widget.setProperty("role", role)
    return widget


class TravellingLens(QWidget):
    """La lente mientras viaja: se despega como cristal, aumenta lo que cruza y se posa en la opción elegida."""
    MARGIN = QMargins(26, 14, 26, 26)

    def __init__(self, track, start):
        self.track, top = track, track.window()
        super().__init__(top)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.origin = track.mapTo(top, QPoint())
        span = QRect()
        for option in track.options():
            span = span.united(option.geometry())
        self.setGeometry(span.translated(self.origin).marginsAdded(self.MARGIN).intersected(top.rect()))
        self.offset = QPointF(self.origin - self.pos())
        center = QRectF(start).center() + self.offset
        self.x, self.y = glass.Spring(center.x()), glass.Spring(center.y())
        self.w, self.h, self.press = glass.Spring(start.width()), glass.Spring(start.height()), glass.Spring()
        ratio, engine = self.devicePixelRatioF(), glass.engine()
        # Una sola foto de lo que hay debajo sirve para todo el viaje.
        back = top.grab(self.geometry()).toImage()
        front = glass.canvas(self.size(), ratio)
        with QPainter(front) as p:
            for option in track.options():
                option.face = True
                option.render(p, (QPointF(option.pos()) + self.offset).toPoint(), QRegion(), QWidget.RenderFlag(0))
                option.face = False
        self.back, self.front = engine.texture(back), engine.texture(front, soft=False)
        self.image, self.spot, self.arrived = None, QRect(), None
        self.step(0)
        self.show()
        self.raise_()

    def step(self, dt):
        track = self.track
        if not track.isVisible() or track.mapTo(track.window(), QPoint()) != self.origin or not track.current:
            track.land()
            return False
        goal = QRectF(track.current.geometry())
        aim = goal.center() + self.offset
        away = math.hypot(self.x.x - aim.x(), self.y.x - aim.y())
        # Al llegar se posa aunque el muelle rebote un poco. Solo vuelve a despegarse si cambia el destino.
        if away <= .06 * (goal.height() if abs(self.y.x - aim.y()) > abs(self.x.x - aim.x()) else goal.width()):
            self.arrived = track.current
        travelling = self.arrived is not track.current
        if dt:
            moving = [self.x.step(aim.x(), glass.SLIDE, dt), self.y.step(aim.y(), glass.SLIDE, dt),
                      self.w.step(goal.width(), glass.SLIDE, dt), self.h.step(goal.height(), glass.SLIDE, dt),
                      self.press.step(travelling, glass.LIFT, dt)]
            if not any(moving) and not travelling:
                track.land()
                return False
        ratio = self.devicePixelRatioF()
        lens = glass.travelling_lens(QPointF(self.x.x, self.y.x), self.w.x, self.h.x, self.press.x)
        reach = QRectF(lens.center - lens.half, lens.center + lens.half).adjusted(-10, -8, 10, 24)
        area = glass.device_rect(reach, ratio, self.back)
        if area.isEmpty():
            track.land()
            return False
        self.image = glass.engine().draw(lens, self.back, self.front, area, ratio, color("paper"))
        old, self.spot = self.spot, area
        dirty = old.united(area)
        self.update(QRectF(dirty.x()/ratio, dirty.y()/ratio, dirty.width()/ratio, dirty.height()/ratio).toAlignedRect())
        return True

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        with QPainter(self) as p:
            p.drawImage(QPointF(self.spot.x()/ratio, self.spot.y()/ratio), self.image)

    def finish(self):
        glass.engine().release(self.back, self.front)
        self.hide()
        self.deleteLater()


class Track(QFrame):
    """Opciones excluyentes con una marca blanca que se desplaza hasta la elegida."""
    def __init__(self):
        super().__init__()
        self.current = self.lens = None

    def options(self):
        return [option for option in self.findChildren(Button) if option.isCheckable() and option.isVisibleTo(self)]

    def select(self, option, *, animate=True):
        old, self.current = self.current, option
        if self.lens:
            # Un cambio en pleno viaje solo le da otro destino.
            if not animate or option is None:
                self.land()
            return
        if (animate and old and option and old != option and animations_enabled(self) and not high_contrast()
                and glass.engine()):
            for item in self.options():
                item.face = False
            self.lens = True
            self.lens = TravellingLens(self, old.geometry())
            glass.clock().run(self.lens.step)
        self._repaint()

    def land(self):
        lens, self.lens = self.lens, None
        for item in self.findChildren(Button):
            item.face = None
        if lens:
            glass.clock().drop(lens.step)
            lens.finish()
        self._repaint()

    def _repaint(self):
        self.update()
        for item in self.options():
            item.update()

    def follow(self, option):
        """Sigue el estado marcado de un botón."""
        def changed(checked):
            if checked:
                self.select(option)
            elif option is self.current:
                QTimer.singleShot(0, self, release)

        def release():
            if self.current and not self.current.isChecked():
                self.select(None, animate=False)

        option.toggled.connect(changed)
        if option.isChecked():
            self.current = option

    def paint_ground(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color("blue100") if high_contrast() else color("blue200", 120))
        p.drawRoundedRect(QRectF(self.rect()), self.height()/2, self.height()/2)

    def paintEvent(self, event):
        with QPainter(self) as p:
            self.paint_ground(p)
            if self.current and not self.lens and self.current.isVisibleTo(self):
                shape = QRectF(self.current.geometry())
                radius = shape.height() / 2
                p.setPen(Qt.PenStyle.NoPen)
                if high_contrast():
                    p.setPen(QPen(color("blue700"), 2))
                    shape.adjust(1, 1, -1, -1)
                else:
                    for spread, drop, alpha in ((1.5, 2.5, 9), (.8, 1.6, 12), (.2, .8, 16)):
                        p.setBrush(color("blue900", alpha))
                        p.drawRoundedRect(shape.adjusted(-spread, drop - spread, spread, drop + spread), radius + spread, radius + spread)
                p.setBrush(color("paper"))
                p.drawRoundedRect(shape, radius, radius)


def segments(controls, *, tight=False):
    """Agrupa opciones excluyentes en un único control segmentado."""
    frame = Track()
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(3, 3, 3, 3)
    layout.setSpacing(2)
    for control in controls:
        control.setProperty("tight", tight)
        layout.addWidget(control, 1 if tight else 0)
        if control.isCheckable():
            frame.follow(control)
    return frame


def tidy_form(form):
    """Etiquetas a la izquierda, centradas con su campo, o encima y pegadas a él. El mismo aire en todos los formularios."""
    above = form.rowWrapPolicy() == QFormLayout.RowWrapPolicy.WrapAllRows
    form.setHorizontalSpacing(20)
    form.setVerticalSpacing(6 if above else 14)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    for position in range(form.rowCount()):
        item = form.itemAt(position, QFormLayout.ItemRole.LabelRole)
        if item and isinstance(item.widget(), QLabel) and item.widget().text():
            item.widget().setProperty("role", "field")
            item.widget().setMinimumHeight(0 if above else 40)
            item.widget().setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def clearable(edit):
    """Añade el botón de borrar con el icono de la aplicación en lugar del de Qt."""
    edit.setClearButtonEnabled(True)
    for action in edit.findChildren(QAction):
        if action.objectName() == "_q_qlineeditclearaction":
            action.setIcon(icon("x", "muted", 16))


def image_label(path, height, tint=None):
    """Imagen a la altura indicada, nítida con cualquier escala de Windows. «tint» colorea un rótulo blanco."""
    widget = QLabel()
    pixmap = QPixmap(str(path)).scaledToHeight(height * 3, Qt.TransformationMode.SmoothTransformation)
    if tint:
        with QPainter(pixmap) as p:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p.fillRect(pixmap.rect(), color(tint))
    pixmap.setDevicePixelRatio(3)
    widget.setPixmap(pixmap)
    widget.setFixedSize(round(pixmap.width() / 3), height)
    return widget


def paint_waves(p, width, height):
    """Fondo de ondas claras. Da al cristal algo que doblar sin quitar protagonismo al contenido."""
    def gradient(x1, y1, x2, y2, *stops):
        fill = QLinearGradient(x1, y1, x2, y2)
        for position, name, alpha in stops:
            fill.setColorAt(position, color(name, alpha))
        return fill

    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # El dibujo mide 1440 × 900 y se estira hasta llenar la ventana.
    p.scale(width / 1440, height / 900)
    p.fillRect(QRectF(0, 0, 1440, 900), gradient(0, 0, 1440, 900, (0, "canvas", 255), (.5, "mist", 255), (1, "haze", 255)))
    for start, curves, end, fill in (
        ((-120, 220), ((260, 60, 560, 360, 980, 180), (1220, 80, 1380, 120, 1560, 40), None, (1560, 420),
                       (1220, 520, 880, 260, 480, 420), (220, 520, 40, 460, -120, 520)), None,
         gradient(-120, 40, 1560, 330, (0, "paper", 191), (.55, "blue300", 82), (1, "paper", 166))),
        ((-100, 620), ((300, 440, 680, 760, 1100, 540), (1300, 440, 1420, 480, 1560, 420), None, (1560, 940), (-100, 940)), None,
         gradient(1560, 420, -100, 940, (0, "blue300", 92), (.5, "paper", 153), (1, "blue200", 102))),
        ((-80, 80), ((360, 240, 740, -40, 1180, 140), (1340, 200, 1460, 160, 1560, 120), None, (1560, 0), (-80, 0)), None,
         color("paper", 122)),
    ):
        path = QPainterPath(QPointF(*start))
        for curve in filter(None, curves):
            path.cubicTo(*curve) if len(curve) == 6 else path.lineTo(*curve)
        path.closeSubpath()
        p.fillPath(path, fill)
    p.restore()


class Surface(QWidget):
    """Ventana con el tema de la marca. Atiende el contraste alto de Windows también en marcha."""
    waves = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.late = QTimer(self, singleShot=True, interval=90)
        self.late.timeout.connect(self._refresh_waves)
        self._hints = QApplication.styleHints()
        self._access = self._hints.accessibility()
        self._contrast(self._access.contrastPreference())
        self._access.contrastPreferenceChanged.connect(self._contrast)

    def _contrast(self, preference):
        self.solid = preference == Qt.ContrastPreference.HighContrast
        self.setStyleSheet(stylesheet(self.solid))
        for control in self.findChildren(QWidget):
            if isinstance(control, Glassy) and control.isVisible():
                control.refresh_glass()
        self.update()

    def paint_ground(self, p):
        if self.solid:
            p.fillRect(self.rect(), color("paper"))
            return
        if self.waves is None:
            image = glass.canvas(self.size(), self.devicePixelRatioF())
            with QPainter(image) as painter:
                paint_waves(painter, self.width(), self.height())
            self.waves, self.waves_key = QPixmap.fromImage(image), (self.size(), self.devicePixelRatioF())
        if self.waves_key != (self.size(), self.devicePixelRatioF()):
            self.late.start()
        p.drawPixmap(self.rect(), self.waves)

    def _refresh_waves(self):
        self.waves = None
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            self.paint_ground(p)
            if self.solid:
                return
            for panel in self.findChildren(Card):
                if panel.isVisible():
                    place = QRect(panel.mapTo(self, QPoint()), panel.size())
                    view = panel.parentWidget()
                    while view is not self and not isinstance(view.parentWidget(), QScrollArea):
                        view = view.parentWidget()
                    # Al desplazar una página, las sombras se cortan arriba y abajo, no a los lados.
                    top = view.mapTo(self, QPoint()).y() if view is not self else 0
                    p.setClipRect(QRect(0, top, self.width(), view.height()))
                    paint_shadow(p, place)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.solid:
            tint_title_bar(self)


class Sidebar(Track):
    """Panel lateral con las secciones. La lente de cristal viaja hasta la que se abre."""
    INSET = 10

    def paint_ground(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        solid = high_contrast()
        p.setPen(QPen(color("border") if solid else color("paper", 230), 1))
        p.setBrush(color("paper") if solid else color("blue200", 107))
        shape = QRectF(self.rect()).adjusted(self.INSET + .5, self.INSET + .5, -.5, -self.INSET - .5)
        p.drawRoundedRect(shape, RADIUS, RADIUS)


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
                p.setFont(typeface("bodyStrong"))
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
        shape.addRoundedRect(QRectF(self.rect()).adjusted(0, 0, 0, RADIUS + 4), RADIUS - 1, RADIUS - 1)
        fill = QLinearGradient(0, 0, self.width(), self.height())
        fill.setColorAt(0, color("blue600"))
        fill.setColorAt(1, color("blue800"))
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            p.setClipRect(self.rect())
            p.fillPath(shape, fill)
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
        fill = "blue150" if selected else "blue100" if index.row() == table.hovered else None
        whole = QRectF(0, option.rect.top(), table.viewport().width(), option.rect.height())
        painter.setClipRect(option.rect)
        if fill:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color(fill))
            painter.drawRoundedRect(whole.adjusted(0, 1, 0, -2), 11, 11)
        else:
            painter.fillRect(QRectF(10, option.rect.bottom(), whole.width() - 20, 1), color("line"))
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        if text and table.indexWidget(index) is None:
            area = option.rect.adjusted(10, 0, -10, 0)
            if index.column() == table.status_column:
                self._pill(painter, option, area, text)
            else:
                brush = index.data(Qt.ItemDataRole.ForegroundRole)
                painter.setPen(brush.color() if brush else color("ink"))
                font = typeface("bodyStrong" if index.column() == table.strong_column else "body")
                alignment = Qt.AlignmentFlag(index.data(Qt.ItemDataRole.TextAlignmentRole) or Qt.AlignmentFlag.AlignVCenter)
                if alignment & Qt.AlignmentFlag.AlignRight:
                    # Una cifra cortada se lee mal: antes de recortarla se reduce la letra.
                    area, size = option.rect.adjusted(3, 0, -10, 0), font.pixelSize()
                    while size > 12 and QFontMetrics(font).horizontalAdvance(text) > area.width():
                        size -= 1
                        font.setPixelSize(size)
                painter.setFont(font)
                painter.drawText(area, alignment,
                                 QFontMetrics(font).elidedText(text.replace("\n", " "), Qt.TextElideMode.ElideRight, area.width()))
        painter.restore()

    def _pill(self, painter, option, area, text):
        ink, soft = PILLS[TONES.get(text, "off")]
        font = typeface("captionStrong")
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
        self.verticalHeader().setDefaultSectionSize(44)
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
