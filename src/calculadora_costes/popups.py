"""Listas, menús y calendario. Salen de su control como una hoja de cristal esmerilado."""

import math

from PySide6.QtCore import QDate, QEvent, QLocale, QMargins, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAccessible, QAccessibleEvent, QFontMetrics, QGuiApplication, QPainter, QPen, QRegion
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDateEdit, QFrame, QHBoxLayout, QListView, QMenu, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from . import glass
from .business import search_key
from .theme import color, typeface
from .ui_widgets import (
    RADIUS, Arrow, Glassy, KeyboardFocus, animations_enabled, button, high_contrast, icon, paint_shadow, seal_path,
)

ROW, INSET = 40, 6
# Muelles: (frecuencia, amortiguación). Abrir tarda unas dos décimas; la cápsula llega antes que la vista.
OPEN, GLIDE, FADE = (25, .8), (34, .86), (26, .95)


def seat(anchor, size, window, screen, least=0):
    """Sitio de una hoja junto a su control: dentro de la ventana si cabe y, si no, en la pantalla."""
    gap, edge = 6, 8
    inside = QRect(window.mapToGlobal(QPoint()), window.size()).intersected(screen)
    place = None
    for zone in (inside, screen):
        below, above = zone.bottom() - anchor.bottom() - gap - edge, anchor.top() - zone.top() - gap - edge
        # Una lista larga baja en cuanto caben sus primeras filas: hacia arriba taparía lo que se acaba de rellenar.
        down = below >= (least or size.height()) or below >= above
        height = min(size.height(), below if down else above)
        if height >= (least or size.height()):
            place = QRect(anchor.left(), anchor.bottom() + 1 + gap if down else anchor.top() - gap - height, size.width(), height)
            break
    else:
        # Una pantalla muy baja: se ve entera aunque tape su control.
        zone, height = screen, min(size.height(), screen.height() - 2*edge)
        place = QRect(anchor.left(), max(screen.top() + edge, min(anchor.bottom() + gap, screen.bottom() - edge - height)), size.width(), height)
    if place.right() > zone.right() - edge:
        place.moveRight(max(anchor.right(), zone.left() + edge + place.width()))
    if place.right() > screen.right() - edge:
        place.moveRight(screen.right() - edge)
    place.moveLeft(max(place.left(), screen.left() + edge))
    return place


class Sheet:
    """La hoja de cristal: nace con la forma de su control y crece hasta su sitio."""
    PAD = QMargins(30, 20, 30, 42)

    def __init__(self, host, moved=None):
        self.host, self.moved = host, moved
        self.back = self.image = None
        self.edges, self.goal = [glass.Spring() for _ in range(4)], QRectF()
        self.settled = True

    def start(self, window, place, anchor):
        """«place» y «anchor» en coordenadas de pantalla. La ventana del desplegable ya está en su sitio."""
        origin = self.host.geometry().topLeft()
        self.stop()
        self.goal = QRectF(place.translated(-origin))
        first = QRectF(anchor.translated(-origin))
        first.moveTop(self.goal.top() if place.top() >= anchor.top() else self.goal.bottom() - first.height())
        moving = animations_enabled(self.host)
        for spring, a, b in zip(self.edges, self._sides(first if moving else self.goal), self._sides(self.goal)):
            spring.x, spring.v = a, 0.0
        self.settled = not moving
        if glass.engine() and not high_contrast():
            # Una foto de lo que hay debajo. Fuera de la ventana no se mira: ahí el fondo es liso.
            ratio, area = self.host.devicePixelRatioF(), QRect(window.mapFromGlobal(origin), self.host.size())
            image = glass.canvas(area.size(), ratio, color("mist"))
            seen = area.intersected(window.rect())
            if not seen.isEmpty():
                with QPainter(image) as p:
                    p.drawPixmap(seen.topLeft() - area.topLeft(), window.grab(seen))
            self.back = glass.engine().texture(image)
        self._draw()
        if self.moved:
            self.moved()
        if moving:
            glass.clock().run(self.step)

    def resize(self, goal):
        """La lista cambia de alto mientras se escribe."""
        if goal != self.goal:
            self.goal = QRectF(goal)
            if animations_enabled(self.host):
                self.settled = False
                glass.clock().run(self.step)
            else:
                for spring, value in zip(self.edges, self._sides(self.goal)):
                    spring.x, spring.v = value, 0.0
                self._draw()

    def stop(self):
        glass.clock().drop(self.step)
        self.settled, self.image = True, None
        if self.back:
            glass.engine().release(self.back)
            self.back = None

    @staticmethod
    def _sides(rect):
        return rect.left(), rect.top(), rect.right(), rect.bottom()

    @property
    def shape(self):
        left, top, right, bottom = (spring.x for spring in self.edges)
        return QRectF(left, top, right - left, bottom - top)

    def step(self, dt):
        if not self.host.isVisible():
            return False
        moving = [spring.step(value, OPEN, dt) for spring, value in zip(self.edges, self._sides(self.goal))]
        self.settled = not any(moving)
        self._draw()
        if self.moved:
            self.moved()
        self.host.update()
        return not self.settled

    def _draw(self):
        if self.back:
            area = QRect(0, 0, self.back.width(), self.back.height())
            self.image = glass.engine().draw(glass.sheet_lens(self.shape, RADIUS), self.back, None, area,
                                             self.host.devicePixelRatioF(), color("paper"))

    def paint(self, p):
        if self.image:
            p.drawImage(QPointF(), self.image)
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        solid = high_contrast()
        if not solid:
            paint_shadow(p, self.shape)
        p.setPen(QPen(color("border" if solid else "edge"), 1))
        p.setBrush(color("paper"))
        p.drawRoundedRect(self.shape.adjusted(.5, .5, -.5, -.5), RADIUS, RADIUS)

    def reveal(self, rect):
        """Cuánto se ve una fila según lo que ha crecido la hoja."""
        if self.settled:
            return 1.0
        shape, middle = self.shape, rect.center().y()
        return glass.clamp(min(shape.bottom() - middle, middle - shape.top()) / (rect.height() * .5) - .1)


class Marker:
    """Marca de la opción señalada. Se desliza de una a otra en lugar de saltar."""
    def __init__(self, view, paint):
        self.view, self.shape, self.goal, self.shown = view, paint, QRectF(), False
        self.x, self.y, self.alpha = (glass.Spring() for _ in range(3))

    def aim(self, rect):
        shown = rect is not None
        if shown == self.shown and (not shown or QRectF(rect) == self.goal):
            return
        jump = self.alpha.x < .1 or not animations_enabled(self.view)
        self.shown = shown
        if shown:
            self.goal = QRectF(rect)
            if jump:
                self.x.x, self.y.x, self.x.v, self.y.v = self.goal.x(), self.goal.y(), 0.0, 0.0
        if animations_enabled(self.view):
            glass.clock().run(self.step)
        else:
            self.alpha.x = float(shown)
        self.view.update()

    def step(self, dt):
        if not self.view.isVisible():
            return False
        moving = [self.x.step(self.goal.x(), GLIDE, dt), self.y.step(self.goal.y(), GLIDE, dt), self.alpha.step(self.shown, FADE, dt)]
        self.view.update()
        return any(moving)

    def reset(self):
        glass.clock().drop(self.step)
        self.shown, self.goal, self.alpha.x, self.alpha.v = False, QRectF(), 0.0, 0.0

    def paint(self, p, offset=0):
        if self.alpha.x > .01:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setOpacity(p.opacity() * glass.clamp(self.alpha.x))
            self.shape(p, QRectF(self.x.x, self.y.x - offset, self.goal.width(), self.goal.height()))
            p.restore()


def paint_capsule(p, rect):
    radius = min(RADIUS - INSET, rect.height() / 2)
    p.setPen(QPen(color("blue700"), 2) if high_contrast() else QPen(color("paper", 200), 1))
    p.setBrush(color("blue150"))
    p.drawRoundedRect(rect.adjusted(.5, .5, -.5, -.5), radius, radius)


class Popover(QWidget):
    """Ventana de un desplegable: la hoja de cristal y, dentro, su contenido."""
    closed = Signal()

    def __init__(self, control, content, inset=INSET):
        super().__init__(control, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.control, self.content, self.inset, self.passing = control, content, inset, False
        self.sheet = Sheet(self, self._clip)
        content.setParent(self)

    def open(self, size, least=0):
        control = self.control
        anchor = QRect(control.mapToGlobal(QPoint()), control.size())
        size = size.grownBy(QMargins(self.inset, self.inset, self.inset, self.inset))
        place = seat(anchor, size, control.window(), control.screen().availableGeometry(), least)
        if least and place.height() < size.height():
            # La lista no cabe entera: termina en media fila para que se note que sigue.
            height = (place.height() - 2*self.inset - ROW//2) // ROW * ROW + ROW//2 + 2*self.inset
            place = QRect(place.left(), place.top() if place.top() > anchor.top() else place.bottom() + 1 - height, place.width(), height)
        self.setGeometry(place.marginsAdded(Sheet.PAD))
        self._fit(QRectF(place.translated(-self.pos())))
        self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay, False)
        self.show()
        self.sheet.start(control.window(), place, anchor)

    def _fit(self, shape):
        inside = shape.toRect().marginsRemoved(QMargins(self.inset, self.inset, self.inset, self.inset))
        self.content.setGeometry(inside)

    def resize_to(self, height):
        """Ajusta el alto sin mover el borde que toca el control."""
        shape = QRectF(self.sheet.goal)
        height = min(height + 2*self.inset, self.height() - Sheet.PAD.top() - Sheet.PAD.bottom())
        if self.pos().y() + shape.top() < self.control.mapToGlobal(QPoint()).y():
            shape.setTop(shape.bottom() - height)
        else:
            shape.setHeight(height)
        self._fit(shape)
        self.sheet.resize(shape)

    def _clip(self):
        if self.sheet.settled:
            self.content.clearMask()
        else:
            self.content.setMask(QRegion(self.sheet.shape.toAlignedRect().translated(-self.content.pos())))

    def paintEvent(self, event):
        with QPainter(self) as p:
            self.sheet.paint(p)

    def mousePressEvent(self, event):
        if not self.sheet.goal.contains(event.position()):
            # Pulsar otra vez en su control lo cierra, sin volver a abrirlo.
            control = self.control
            self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay,
                              control.rect().contains(control.mapFromGlobal(event.globalPosition().toPoint())))
            self.close()

    def event(self, event):
        # Al buscar, el teclado sigue en el campo. La lista solo atiende las flechas, Intro y Escape.
        if (event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride)
                and self.content.focusPolicy() == Qt.FocusPolicy.NoFocus and not self.focusWidget()):
            # Lo que la lista no usa sube otra vez hasta aquí: no hay que devolvérselo.
            if not self.passing:
                self.passing = True
                try:
                    QApplication.sendEvent(self.content, event)
                finally:
                    self.passing = False
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.sheet.stop()
        self.content.clearMask()
        self.closed.emit()


class OptionDelegate(QStyledItemDelegate):
    """Una opción: el nombre, los datos secundarios a la derecha y la marca de la elegida."""
    def sizeHint(self, option, index):
        return QSize(0, ROW)

    def paint(self, p, option, index):
        view, rect = self.parent(), QRectF(option.rect)
        hot, enabled = index == view.hot, bool(index.flags() & Qt.ItemFlag.ItemIsEnabled)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(view.strength(rect))
        area = rect.adjusted(13, 0, -13, 0)
        if view.chosen is not None and view.ticks:
            if index.row() == view.chosen():
                mark = icon("check", "blue600", 18)
                mark.paint(p, QRect(round(area.right()) - 18, round(rect.center().y()) - 9, 18, 18))
            area.setRight(area.right() - 28)
        name, _, extra = str(index.data(Qt.ItemDataRole.DisplayRole) or "").partition(" · ")
        font, bold, small = typeface("body"), typeface("bodyStrong"), typeface("caption")
        metrics, tiny = QFontMetrics(font), QFontMetrics(small)
        if extra:
            wide = min(tiny.horizontalAdvance(extra) + 2, area.width() * .5)
            p.setFont(small)
            p.setPen(color("muted"))
            p.drawText(QRectF(area.right() - wide, rect.top(), wide, rect.height()),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       tiny.elidedText(extra, Qt.TextElideMode.ElideRight, round(wide)))
            area.setRight(area.right() - wide - 12)
        ink = color("hint" if not enabled else "blue700" if hot else "ink")
        start, end = view.match(name) if metrics.horizontalAdvance(name) <= area.width() - 8 else (0, 0)
        x = area.left()
        for part, strong in ((name[:start], False), (name[start:end], True), (name[end:], False)):
            if part:
                face = bold if strong else font
                p.setFont(face)
                p.setPen(color("blue600") if strong else ink)
                space = QRectF(x, rect.top(), area.right() - x, rect.height())
                size = QFontMetrics(face)
                p.drawText(space, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           size.elidedText(part, Qt.TextElideMode.ElideRight, round(space.width())))
                x += size.horizontalAdvance(part)
        p.restore()


class OptionList(QListView):
    """Lista de opciones de un desplegable. También hace de lista de resultados al buscar."""
    picked = Signal(object)

    def __init__(self, chosen=None):
        super().__init__()
        self.setProperty("role", "options")
        self.chosen, self.ticks, self.needle, self.hot, self.host, self.opener = chosen, False, "", None, None, None
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setEditTriggers(QListView.EditTrigger.NoEditTriggers)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.viewport().setAutoFillBackground(False)
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self.marker = Marker(self.viewport(), paint_capsule)
        self.restyle()

    def restyle(self):
        self.setItemDelegate(OptionDelegate(self))

    def rows(self):
        return self.model().rowCount(self.rootIndex()) if self.model() else 0

    def tall(self):
        """Alto de la lista. Los doce meses caben enteros; en las más largas asoma media fila para que se note que siguen."""
        rows = self.rows()
        return ROW * rows if rows <= 12 else ROW*9 + ROW//2

    def point(self, index):
        """Señala una opción con el ratón o con el teclado."""
        self.hot = index if index.isValid() else None
        self._aim()

    def _aim(self):
        rect = QRectF(self.visualRect(self.hot)).translated(0, self.verticalOffset()) if self.hot is not None else None
        self.marker.aim(rect if rect and not rect.isEmpty() else None)
        self.viewport().update()

    def match(self, name):
        """Tramo del nombre que coincide con lo buscado, sin distinguir tildes ni mayúsculas."""
        letters = [(place, letter) for place, char in enumerate(name) for letter in search_key(char)] if self.needle else []
        start = "".join(letter for _, letter in letters).find(self.needle) if letters else -1
        return (letters[start][0], letters[start + len(self.needle) - 1][0] + 1) if start >= 0 else (0, 0)

    def strength(self, rect):
        """Las filas aparecen con la hoja y se atenúan donde la lista continúa."""
        bar, middle, soft = self.verticalScrollBar(), rect.center().y(), rect.height() * .5
        value = self.host.sheet.reveal(rect.translated(QPointF(self.pos()))) if self.host else 1.0
        if bar.value() > bar.minimum():
            value *= glass.clamp(middle / soft, .3)
        if bar.value() < bar.maximum():
            value *= glass.clamp((self.viewport().height() - middle) / soft, .3)
        return value

    def currentChanged(self, current, previous):
        super().currentChanged(current, previous)
        self.point(current)

    def mouseMoveEvent(self, event):
        index = self.indexAt(event.position().toPoint())
        if index.isValid() and index.flags() & Qt.ItemFlag.ItemIsEnabled:
            if self.opener:
                self.point(index)
            else:
                self.setCurrentIndex(index)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if self.opener:
            self.point(self.currentIndex())

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        index = self.indexAt(event.position().toPoint())
        if not self.opener and event.button() == Qt.MouseButton.LeftButton and index.isValid() and index.flags() & Qt.ItemFlag.ItemIsEnabled:
            self.picked.emit(index)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Tab:
            self.host.close()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        with QPainter(self.viewport()) as p:
            if self.host:
                p.setOpacity(self.host.sheet.reveal(QRectF(0, self.marker.y.x - self.verticalOffset() + self.y(), 1, ROW)))
            self.marker.paint(p, self.verticalOffset())
        super().paintEvent(event)

    # QCompleter coloca su lista como una ventana suelta. Aquí vive dentro de la hoja, que decide su sitio.
    def setVisible(self, visible):
        super().setVisible(visible)
        if self.opener:
            if visible:
                self.opener()
            elif self.host.isVisible():
                self.host.close()

    def _keep(self):
        if self.opener and self.host.isVisible():
            self.opener()

    def moveEvent(self, event):
        super().moveEvent(event)
        self._keep()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._keep()
        self._aim()


class Dropdown(Arrow, QComboBox):
    """QComboBox que abre su lista en una hoja de cristal."""
    WIDEST = 460
    popover = None

    def __init__(self):
        super().__init__()
        options = OptionList(self.currentIndex)
        options.ticks = True
        options.picked.connect(self._pick)
        self.setView(options)

    def _width(self, options):
        """Ancho para leer las opciones. En las listas largas basta con el del campo."""
        rows, wide = options.rows(), 0
        if rows <= 40:
            metrics = QFontMetrics(self.font())
            wide = max((metrics.horizontalAdvance(self.itemText(row)) for row in range(rows)), default=0) + 26 + 28 + 14
        return max(self.width() - 2*INSET, min(wide, self.WIDEST))

    def showPopup(self):
        options = self.view()
        if not self.count():
            return
        if self.popover is None:
            self.popover = Popover(self, options)
            self.popover.closed.connect(self._closed)
            options.host = self.popover
        elif options.parent() is not self.popover:
            options.setParent(self.popover)
        options.marker.reset()
        current = self.model().index(self.currentIndex(), self.modelColumn(), self.rootModelIndex())
        options.show()
        options.setFocus(Qt.FocusReason.PopupFocusReason)
        height = options.tall()
        self.popover.open(QSize(self._width(options), height), min(height, ROW*5) + 2*INSET)
        options.setCurrentIndex(current)
        options.scrollTo(current, QListView.ScrollHint.PositionAtCenter)
        options.point(current)
        self.turn(True)

    def hidePopup(self):
        if self.popover and self.popover.isVisible():
            self.popover.close()
        super().hidePopup()

    def _closed(self):
        self.turn(False)

    def _pick(self, index):
        row = index.row()
        self.hidePopup()
        if row != self.currentIndex():
            self.setCurrentIndex(row)
        elif self.isEditable():
            self.lineEdit().setText(self.itemText(row))
        self.activated.emit(row)
        self.textActivated.emit(self.itemText(row))

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            self.paint_arrow(p, self.width() - 21)


class Select(KeyboardFocus, Glassy, Dropdown):
    """Elección de una lista cerrada: una cápsula de cristal, como los botones."""
    def __init__(self, *, flat=False):
        super().__init__()
        self.flat = flat
        self.setProperty("choice", True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def wants_glass(self):
        return not self.flat

    def initStyleOption(self, option):
        super().initStyleOption(option)
        room = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, self).width()
        option.currentText = self.fontMetrics().elidedText(option.currentText, Qt.TextElideMode.ElideRight, max(room, 24))

    def turn(self, opened):
        super().turn(opened)
        if self.layer:
            self.layer.react(pressed=opened, hovered=self.underMouse(), point=QPointF(self.rect().center()))


class MenuSkin(QObject):
    """Dibuja un QMenu como una hoja de cristal. Qt sigue llevando el teclado, los atajos y el lector de pantalla."""
    def __init__(self, menu, control=None):
        super().__init__(menu)
        self.menu, self.control = menu, control
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        pad = Sheet.PAD
        menu.setContentsMargins(pad.left() + INSET, pad.top() + INSET, pad.right() + INSET, pad.bottom() + INSET)
        self.sheet, self.marker = Sheet(menu), Marker(menu, paint_capsule)
        menu.installEventFilter(self)

    def eventFilter(self, menu, event):
        kind = event.type()
        if kind == QEvent.Type.Paint:
            self._paint()
            return True
        if kind == QEvent.Type.Show:
            self._open()
        elif kind == QEvent.Type.Hide:
            self.sheet.stop()
            self.marker.reset()
            if self.control:
                self.control.turn(False)
        elif kind == QEvent.Type.MouseButtonPress and menu.rect().contains(event.position().toPoint()) and not self.sheet.goal.contains(event.position()):
            menu.close()
            return True
        return False

    def _open(self):
        menu, control = self.menu, self.control
        size = menu.size().shrunkBy(Sheet.PAD)
        if control:
            anchor, window = QRect(control.mapToGlobal(QPoint()), control.size()), control.window()
        else:
            # Menú contextual: sale del puntero.
            anchor, window = QRect(menu.pos(), QSize(1, 1)), menu.parentWidget().window() if menu.parentWidget() else menu
        place = seat(anchor, size, window, (control or menu).screen().availableGeometry())
        menu.move(place.topLeft() - QPoint(Sheet.PAD.left(), Sheet.PAD.top()))
        self.sheet.start(window, place, anchor)
        if control:
            control.turn(True)

    def _paint(self):
        menu, active = self.menu, self.menu.activeAction()
        usable = active and active.isEnabled() and not active.isSeparator()
        self.marker.aim(QRectF(menu.actionGeometry(active)) if usable else None)
        with QPainter(menu) as p:
            self.sheet.paint(p)
            self.marker.paint(p)
            for action in menu.actions():
                if not action.isVisible():
                    continue
                rect = QRectF(menu.actionGeometry(action))
                p.setOpacity(self.sheet.reveal(rect))
                if action.isSeparator():
                    p.setPen(QPen(color("line"), 1))
                    p.drawLine(QPointF(rect.left() + 12, rect.center().y()), QPointF(rect.right() - 12, rect.center().y()))
                    continue
                name, _, keys = action.text().partition("\t")
                keys = keys or action.shortcut().toString()
                p.setFont(typeface("body"))
                p.setPen(color("hint" if not action.isEnabled() else "blue700" if action is active or action == active else "ink"))
                if not action.isEnabled():
                    p.setOpacity(p.opacity() * .7)
                area = rect.adjusted(14, 0, -14, 0)
                p.drawText(area, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextHideMnemonic, name)
                if keys:
                    p.setFont(typeface("caption"))
                    p.setPen(color("muted"))
                    p.drawText(area, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, keys)


class Days(QWidget):
    """Cuadrícula de días o de meses. El sello del logo marca la fecha elegida."""
    picked, turned = Signal(QDate), Signal()
    CELL, HEAD = QSize(44, 38), 26

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setFixedSize(7 * self.CELL.width(), self.HEAD + 6 * self.CELL.height())
        self.date = self.page = QDate.currentDate()
        self.low, self.high, self.months, self.hover = QDate(), QDate(), False, -1
        self.slide, self.old = glass.Spring(), None
        self.marker = Marker(self, self._seal)

    def begin(self, date, low, high):
        self.low, self.high, self.months, self.hover, self.old = low, high, False, -1, None
        self.date = max(low, min(high, date))
        self.page = QDate(self.date.year(), self.date.month(), 1)
        self.slide.x = self.slide.v = 0.0
        self.marker.reset()
        self._mark()

    def cells(self, page=None):
        """Casillas visibles: (rótulo, fecha, de este mes, se puede elegir)."""
        page = page or self.page
        if self.months:
            names = [QLocale(QLocale.Language.Spanish).standaloneMonthName(n, QLocale.FormatType.LongFormat).capitalize() for n in range(1, 13)]
            firsts = [QDate(page.year(), n, 1) for n in range(1, 13)]
            return [(name, first, True, first.addMonths(1) > self.low and first <= self.high) for name, first in zip(names, firsts)]
        first = page.addDays(1 - page.dayOfWeek())
        days = [first.addDays(n) for n in range(42)]
        return [(str(day.day()), day, day.month() == page.month(), self.low <= day <= self.high) for day in days]

    def rect_of(self, n):
        if self.months:
            wide, tall = self.width() / 3, self.height() / 4
            return QRectF(n % 3 * wide, n // 3 * tall, wide, tall)
        return QRectF(n % 7 * self.CELL.width(), self.HEAD + n // 7 * self.CELL.height(), self.CELL.width(), self.CELL.height())

    def _place(self):
        """Casilla de la fecha elegida, o ninguna si está en otra página."""
        for n, (_, day, _, _) in enumerate(self.cells()):
            if (day.year(), day.month()) == (self.date.year(), self.date.month()) if self.months else day == self.date:
                return n
        return None

    def _mark(self):
        n = self._place()
        self.marker.aim(self.rect_of(n) if n is not None else None)
        text = QLocale(QLocale.Language.Spanish).toString(self.date, "dddd d 'de' MMMM 'de' yyyy")
        self.setAccessibleName(text)
        QAccessible.updateAccessibility(QAccessibleEvent(self, QAccessible.Event.NameChanged))
        self.update()

    def _seal(self, p, rect):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color("blue600"))
        if self.months:
            shape = rect.adjusted(5, 9, -5, -9)
            p.drawRoundedRect(shape, shape.height() / 2, shape.height() / 2)
        else:
            p.drawPath(seal_path(rect.center(), 18.5))

    def show_page(self, page):
        """Pasa a otro mes, o a otro año en la vista de meses."""
        if not (page.addMonths(12 if self.months else 1) > self.low and page <= self.high):
            return
        way = 1 if page > self.page else -1
        old, self.page, self.hover = self.page, page, -1
        if animations_enabled(self):
            self.old, self.slide.x, self.slide.v = old, float(way), 0.0
            glass.clock().run(self._slide)
        self.marker.reset()
        self._mark()
        self.turned.emit()

    def _slide(self, dt):
        moving = self.slide.step(0, (18, .9), dt)
        if not moving:
            self.old = None
        self.update()
        return moving and self.isVisible()

    def step_page(self, way):
        page = self.page.addYears(way) if self.months else self.page.addMonths(way)
        if self.months:
            page = QDate(page.year(), 1, 1) if way > 0 else QDate(page.year(), 12, 1)
        self.show_page(page)

    def switch(self):
        self.months = not self.months
        self.hover, self.old = -1, None
        self.marker.reset()
        self._mark()
        self.turned.emit()

    def go(self, date):
        """Mueve la fecha elegida con el teclado."""
        self.date = max(self.low, min(self.high, date))
        page = QDate(self.date.year(), self.date.month(), 1)
        if page != self.page and not (self.months and page.year() == self.page.year()):
            self.show_page(page)
        else:
            self.page = page
            self._mark()

    def _choose(self, n):
        _, day, _, allowed = self.cells()[n]
        if not allowed:
            return
        if self.months:
            self.page = day
            self.switch()
        else:
            self.date = day
            self._mark()
            self.picked.emit(day)

    def _at(self, point):
        return next((n for n, cell in enumerate(self.cells()) if self.rect_of(n).contains(QPointF(point)) and cell[3]), -1)

    def mouseMoveEvent(self, event):
        hover = self._at(event.position())
        if hover != self.hover:
            self.hover = hover
            self.setCursor(Qt.CursorShape.PointingHandCursor if hover >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hover = -1
        self.update()

    def mouseReleaseEvent(self, event):
        n = self._at(event.position())
        if n >= 0 and event.button() == Qt.MouseButton.LeftButton:
            self._choose(n)

    def wheelEvent(self, event):
        if event.angleDelta().y():
            self.step_page(-1 if event.angleDelta().y() > 0 else 1)

    def keyPressEvent(self, event):
        key, date, row = event.key(), self.date, 3 if self.months else 7
        move = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -row, Qt.Key.Key_Down: row}.get(key)
        if move:
            self.go(date.addMonths(move) if self.months else date.addDays(move))
        elif key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            way = -1 if key == Qt.Key.Key_PageUp else 1
            self.go(date.addYears(way) if self.months else date.addMonths(way))
        elif key in (Qt.Key.Key_Home, Qt.Key.Key_End) and not self.months:
            self.go(date.addDays((1 if key == Qt.Key.Key_Home else 7) - date.dayOfWeek()))
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            n = self._place()
            if n is None:
                self.go(date)
            else:
                self._choose(n)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not self.months:
                p.setFont(typeface("captionStrong"))
                p.setPen(color("muted"))
                for n in range(7):
                    name = QLocale(QLocale.Language.Spanish).standaloneDayName(n + 1, QLocale.FormatType.ShortFormat)
                    p.drawText(QRectF(n * self.CELL.width(), 0, self.CELL.width(), self.HEAD), Qt.AlignmentFlag.AlignCenter, name)
                p.setClipRect(QRect(0, self.HEAD, self.width(), self.height() - self.HEAD))
            for page, place in ((self.old, self.slide.x - math.copysign(1, self.slide.x)), (self.page, self.slide.x)):
                if page and abs(place) < 1:
                    p.save()
                    p.translate(place * self.width(), 0)
                    p.setOpacity(1 - abs(place))
                    self._paint_page(p, page)
                    p.restore()

    def _paint_page(self, p, page):
        chosen = self._place() if page == self.page else None
        if chosen is not None:
            self.marker.paint(p)
        today = QDate.currentDate()
        font, strong = typeface("body"), typeface("bodyStrong")
        for n, (name, day, own, allowed) in enumerate(self.cells(page)):
            rect = self.rect_of(n)
            now = (day.year(), day.month()) == (today.year(), today.month()) if self.months else day == today
            if n != chosen and page == self.page and n == self.hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color("blue150"))
                shape = rect.adjusted(5, 9, -5, -9) if self.months else QRectF(rect.center() - QPointF(17, 17), QSize(34, 34))
                p.drawRoundedRect(shape, shape.height() / 2, shape.height() / 2)
            p.setFont(strong if now or n == chosen else font)
            p.setPen(color("paper" if n == chosen else "track" if not allowed else "border" if not own else "blue600" if now else "ink"))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, name)
            if now and n != chosen:
                # Hoy lleva un punto, para no depender solo del color.
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color("blue600"))
                p.drawEllipse(QPointF(rect.center().x(), rect.center().y() + 14), 2, 2)


class Calendar(QWidget):
    """Calendario de un campo de fecha: mes y año arriba, días en medio y un atajo para hoy."""
    def __init__(self):
        super().__init__()
        self.days = Days()
        self.title = button("", self.days.switch, role="month")
        self.title.setToolTip("Cambiar de mes o de año")
        self.before = button("", lambda: self.days.step_page(-1), symbol="chevron-left", role="round")
        self.after = button("", lambda: self.days.step_page(1), symbol="chevron-right", role="round")
        self.today = button("Hoy", lambda: self.days.picked.emit(QDate.currentDate()), role="month")
        for control in (self.title, self.before, self.after, self.today):
            control.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        head = QHBoxLayout()
        head.setSpacing(2)
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(self.before)
        head.addWidget(self.after)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 4)
        layout.setSpacing(2)
        layout.addLayout(head)
        layout.addWidget(self.days)
        layout.addWidget(self.today, 0, Qt.AlignmentFlag.AlignLeft)
        self.days.turned.connect(self._describe)

    def begin(self, date, low, high):
        self.days.begin(date, low, high)
        self.today.setVisible(low <= QDate.currentDate() <= high)
        self._describe()

    def _describe(self):
        days, page = self.days, self.days.page
        month = QLocale(QLocale.Language.Spanish).standaloneMonthName(page.month(), QLocale.FormatType.LongFormat).capitalize()
        self.title.setText(str(page.year()) if days.months else f"{month} {page.year()}")
        span, period = (12, "año") if days.months else (1, "mes")
        first = QDate(page.year(), 1, 1) if days.months else page
        self.before.setEnabled(first > days.low)
        self.after.setEnabled(first.addMonths(span) <= days.high)
        self.before.setAccessibleName(f"{period.capitalize()} anterior")
        self.after.setAccessibleName(f"{period.capitalize()} siguiente")


class DateField(QDateEdit):
    """Fecha española que se escribe o se elige en el calendario."""
    popover = None

    def __init__(self, date):
        super().__init__(date)
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd/MM/yyyy")

    def show_calendar(self):
        if self.popover is None:
            self.calendar = Calendar()
            self.calendar.days.picked.connect(self._pick)
            self.popover = Popover(self, self.calendar)
        self.calendar.begin(self.date(), self.minimumDate(), self.maximumDate())
        self.calendar.ensurePolished()
        self.calendar.show()
        self.calendar.days.setFocus(Qt.FocusReason.PopupFocusReason)
        self.popover.open(self.calendar.sizeHint())

    def _pick(self, date):
        self.popover.close()
        self.setDate(date)

    def _over_icon(self, event):
        return event.position().x() > self.width() - 42

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._over_icon(event):
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.show_calendar()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):
        down = event.key() == Qt.Key.Key_Down and event.modifiers() & Qt.KeyboardModifier.AltModifier
        if down or event.key() == Qt.Key.Key_F4:
            self.show_calendar()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            icon("calendar", "blue600" if self.isEnabled() else "hint", 18).paint(p, QRect(self.width() - 32, (self.height() - 18) // 2, 18, 18))
