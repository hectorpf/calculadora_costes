"""Cristal líquido de los botones y de la lente que recorre las opciones.

Adapta a Qt el motor de liquid-glass (MIT, ver assets/glass): un único contexto de OpenGL dibuja cada
pieza y entrega una imagen. Sin OpenGL 3.3 no hay motor y los controles se quedan con su aspecto plano.
"""

import math
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QGuiApplication, QImage, QOffscreenSurface, QOpenGLContext, QSurfaceFormat, QVector2D, QVector3D, QVector4D,
)
from PySide6.QtOpenGL import (
    QOpenGLFramebufferObject, QOpenGLShader, QOpenGLShaderProgram, QOpenGLTexture, QOpenGLVertexArrayObject,
)

from .theme import ASSETS

VERTEX = """#version 330 core
void main() { gl_Position = vec4(vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2.0 - 1.0, 0.0, 1.0); }
"""
# Muelles: (frecuencia, amortiguación). La lente va más deprisa que en el kit porque la navegación se usa a todas horas.
SLIDE, LIFT, PRESS, HOVER_X, HOVER_Y, LIGHT = (20, .82), (22, .85), (16, .6), (17, .42), (12, .34), (14, .8)


@dataclass
class Lens:
    """Una pieza de cristal en px lógicos, con el origen en la esquina de la imagen de fondo."""
    center: QPointF
    half: QPointF
    radius: float
    unit: float
    bevel: float
    refract: float
    magnify: float
    split: float
    frost: float
    blur: tuple
    shadow: tuple
    strength: float
    light: tuple = (0, 0, 1, 0)


def mix(a, b, t):
    return a + (b - a) * t


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def button_lens(center, width, height, room, press, grow_x, grow_y, light, tint):
    """Botón de cristal claro: se hincha bajo el puntero y crece al pulsarlo, sin pasar del sitio que tiene."""
    p, grow = clamp(press), height * .08
    k = mix(1, min(1.08, 1 + 12 / max(width, 1)), clamp(press, -.12, 1.15))
    half = QPointF(min(width / 2 * k + grow * grow_x, width / 2 + room[0]), min(height / 2 * k + grow * grow_y, height / 2 + room[1]))
    return Lens(center, half, min(half.x(), half.y()), height / 120, mix(50.4, 62, p), mix(44, 37, p), 0, .12, tint,
                (.35, 2.2), (.12 * mix(.55, 1, p), 34 * mix(.6, 1, p), 22 * mix(.5, 1, p)),
                mix(.6, 1, clamp(max(press, grow_x))), light)


def travelling_lens(center, width, height, press):
    """Lente de una fila de opciones: blanca y plana al posarse, clara y más grande mientras viaja."""
    p, clear, optics = clamp(press, -.12, 1.15), clamp(press), .9
    half = QPointF(width / 2 * (1 + .12 * p), height / 2 * (1 + .35 * p))
    frost = 1 - clear
    return Lens(center, half, min(half.x(), half.y()), height / 80, mix(33.6, 62 * optics, clear),
                mix(6, 37, clear) * optics * mix(.06, 1, clear), .12 * clear, .12 * clear, frost,
                (mix(.35, 4, frost), mix(2.2, 4, frost)),
                (.12 * mix(.55, 1, clear) * clear, 34 * optics * mix(.6, 1, clear), 22 * optics * mix(.5, 1, clear)), clear)


def sheet_lens(shape, radius):
    """Hoja de un desplegable: muy esmerilada para leer encima, con el cristal a la vista en el borde."""
    unit = .5
    return Lens(shape.center(), QPointF(shape.width() / 2, shape.height() / 2), min(radius, shape.height() / 2, shape.width() / 2), unit,
                30, 46, 0, .1, .87, (7.4, 3.2), (.17, 34, 15), .34)


class Spring:
    """Muelle amortiguado. step() devuelve si sigue en movimiento."""
    def __init__(self, x=0.0):
        self.x, self.v = float(x), 0.0

    def step(self, target, kind, dt):
        omega, zeta = kind
        d, wd = self.x - target, omega * math.sqrt(1 - zeta * zeta)
        b = (self.v + zeta * omega * d) / wd
        e, cos, sin = math.exp(-zeta * omega * dt), math.cos(wd * dt), math.sin(wd * dt)
        x = (d * cos + b * sin) * e
        self.x, self.v = target + x, e * wd * (b * cos - d * sin) - zeta * omega * x
        scale = max(1.0, abs(target))
        if abs(self.x - target) < .002 * scale and abs(self.v) < .02 * scale:
            self.x, self.v = float(target), 0.0
            return False
        return True


class Clock(QObject):
    """Un solo reloj para todo el movimiento. Se detiene cuando no queda nada por mover."""
    def __init__(self, parent):
        super().__init__(parent)
        self.steps, self.last = [], 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(15)
        self.timer.timeout.connect(self._tick)

    def run(self, step):
        if step not in self.steps:
            self.steps.append(step)
        if not self.timer.isActive():
            self.last = time.perf_counter()
            self.timer.start()

    def drop(self, step):
        if step in self.steps:
            self.steps.remove(step)

    def _tick(self):
        now = time.perf_counter()
        dt, self.last = min(now - self.last, 1 / 30), now
        for step in list(self.steps):
            if step in self.steps and not step(dt):
                self.drop(step)
        if not self.steps:
            self.timer.stop()


class Engine:
    """Contexto único de OpenGL. draw() devuelve la pieza ya dibujada, con transparencia."""
    def __init__(self):
        wanted = QSurfaceFormat()
        wanted.setVersion(3, 3)
        wanted.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        self.context = QOpenGLContext()
        self.context.setFormat(wanted)
        if not self.context.create() or self.context.format().version() < (3, 3) or self.context.isOpenGLES():
            raise RuntimeError("OpenGL 3.3 no está disponible")
        self.surface = QOffscreenSurface()
        self.surface.setFormat(self.context.format())
        self.surface.create()
        if not self.context.makeCurrent(self.surface):
            raise RuntimeError("No se pudo activar OpenGL")
        self.gl = self.context.functions()
        self.program = QOpenGLShaderProgram()
        source = "#version 330 core\n" + (ASSETS / "glass" / "glass.frag").read_text(encoding="utf-8")
        # Qt guarda el programa compilado y los siguientes arranques no repiten el trabajo.
        kinds = QOpenGLShader.ShaderTypeBit
        if not (self.program.addCacheableShaderFromSourceCode(kinds.Vertex, VERTEX)
                and self.program.addCacheableShaderFromSourceCode(kinds.Fragment, source) and self.program.link()):
            raise RuntimeError(self.program.log())
        self.vertices = QOpenGLVertexArrayObject()
        self.vertices.create()
        self.targets = {}
        blank = QImage(1, 1, QImage.Format.Format_RGBA8888)
        blank.fill(Qt.GlobalColor.transparent)
        self.blank = QOpenGLTexture(blank)
        self.context.doneCurrent()

    def texture(self, image, *, soft=True):
        """Sube una imagen. «soft» prepara las versiones reducidas que necesita el desenfoque."""
        self.context.makeCurrent(self.surface)
        texture = QOpenGLTexture(image, QOpenGLTexture.MipMapGeneration.GenerateMipMaps if soft
                                 else QOpenGLTexture.MipMapGeneration.DontGenerateMipMaps)
        texture.setMinMagFilters(QOpenGLTexture.Filter.LinearMipMapLinear if soft else QOpenGLTexture.Filter.Linear,
                                 QOpenGLTexture.Filter.Linear)
        texture.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        return texture

    def release(self, *textures):
        self.context.makeCurrent(self.surface)
        for texture in textures:
            texture.destroy()

    def _target(self, size):
        key = size.width(), size.height()
        if key not in self.targets:
            if len(self.targets) >= 12:
                self.targets.pop(next(iter(self.targets)))
            self.targets[key] = QOpenGLFramebufferObject(size)
        return self.targets[key]

    def draw(self, lens, back, front, area, ratio, tint):
        """Dibuja la parte «area» (px de pantalla) de una pieza sobre su fondo."""
        self.context.makeCurrent(self.surface)
        target, program, unit = self._target(area.size()), self.program, lens.unit
        target.bind()
        self.gl.glViewport(0, 0, area.width(), area.height())
        self.gl.glDisable(0x0BE2)  # GL_BLEND: la imagen se compone después con QPainter.
        program.bind()
        for name, value in (
            ("uSize", QVector2D(back.width(), back.height())), ("uOrigin", QVector2D(area.x(), area.y())),
            ("uCenter", QVector2D(lens.center / unit)), ("uHalf", QVector2D(lens.half / unit)),
            ("uBend", QVector4D(lens.refract, lens.magnify, lens.split, lens.frost)),
            ("uBlur", QVector3D(*lens.blur, math.log2(max(unit * ratio / 2.27, 1e-3)))),
            ("uShadow", QVector3D(*lens.shadow)), ("uColor", QVector3D(tint.redF(), tint.greenF(), tint.blueF())),
            ("uLight", QVector4D(lens.light[0] / unit, lens.light[1] / unit, lens.light[2] / unit, lens.light[3])),
        ):
            program.setUniformValue(name, value)
        for name, value in (("uWindow", area.height()), ("uUnit", unit * ratio), ("uRadius", lens.radius / unit),
                            ("uBevel", lens.bevel), ("uStrength", lens.strength)):
            program.setUniformValue1f(name, float(value))
        back.bind(0)
        (front or self.blank).bind(1)
        program.setUniformValue1i("uBack", 0)
        program.setUniformValue1i("uFront", 1)
        self.vertices.bind()
        self.gl.glDrawArrays(0x0004, 0, 3)  # GL_TRIANGLES
        self.vertices.release()
        image = target.toImage()
        target.release()
        image.setDevicePixelRatio(ratio)
        return image


_engine = _clock = None


def engine():
    """El motor, o None si este equipo no puede dibujar el cristal. Solo se intenta una vez."""
    global _engine
    if _engine is None:
        _engine = False
        if QGuiApplication.platformName() == "windows":
            try:
                _engine = Engine()
            except (RuntimeError, OSError):
                pass
    return _engine or None


def clock():
    global _clock
    if _clock is None:
        _clock = Clock(QGuiApplication.instance())
    return _clock


def canvas(size, ratio, fill=Qt.GlobalColor.transparent):
    """Imagen vacía de un tamaño lógico, a la densidad de la pantalla."""
    image = QImage(QSize(math.ceil(size.width() * ratio), math.ceil(size.height() * ratio)),
                   QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(ratio)
    image.fill(fill)
    return image


def device_rect(rect, ratio, image):
    """Rectángulo lógico en px de pantalla, sin salirse de la imagen."""
    area = QRectF(rect.x() * ratio, rect.y() * ratio, rect.width() * ratio, rect.height() * ratio).toAlignedRect()
    return area.intersected(QRect(0, 0, image.width(), image.height()))
