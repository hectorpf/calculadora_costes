"""Vista del documento que recibe el cliente, aislada del resumen de costes."""

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QSaveFile, QStandardPaths, QUrl
from PySide6.QtGui import QDesktopServices, QPalette
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from .management_ui import column, row, style_dialog
from .theme import color
from .ui_widgets import button, label


class OfferDialog(QDialog):
    def __init__(self, parent, path, total):
        super().__init__(parent)
        self.path = path.resolve()
        self.setWindowTitle("PDF para el cliente")
        height = min(875, parent.screen().availableGeometry().height()-45)
        self.resize(min(880, max(680, round((height-164)*1.43)+45)), height)
        style_dialog(self, parent)
        self.document = QPdfDocument(self)
        # Windows mantiene abierto un PDF cargado por nombre incluso después de cerrar la vista.
        # Mostrar y copiar los mismos bytes evita bloquear el fichero y exportar una versión distinta.
        self.source = QBuffer(self)
        self.source.setData(self.path.read_bytes())
        self.source.open(QIODevice.OpenModeFlag.ReadOnly)
        self.document.load(self.source)
        if self.document.status() != QPdfDocument.Status.Ready:
            raise OSError("No se pudo leer el PDF guardado.")
        layout = column(self, 22, 14)
        head = row()
        head.addWidget(label("PDF para el cliente", "pageTitle"), 1)
        head.addWidget(label(f"{total} sin IVA", "costStrong"))
        head.addSpacing(10)
        self.fit = button("Página completa", self.switch_size, role="small")
        self.fit.setCheckable(True)
        head.addWidget(self.fit)
        layout.addLayout(head)
        self.view = QPdfView(self)
        palette = self.view.palette()
        palette.setColor(QPalette.ColorRole.Dark, color("blue100"))
        self.view.setPalette(palette)
        self.view.viewport().setPalette(palette)
        self.view.setDocument(self.document)
        self.view.setPageMode(QPdfView.PageMode.MultiPage)
        self.view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.view.setAccessibleName("Oferta al cliente. Usa la rueda o las flechas para leer el documento.")
        layout.addWidget(self.view, 1)
        self.message = label("Este PDF no incluye los costes ni el beneficio.", "muted", wrap=True)
        layout.addWidget(self.message)
        actions = row()
        actions.addWidget(button("Volver", self.reject))
        actions.addStretch()
        actions.addWidget(button("Abrir en el visor", self.open_external, symbol="eye"))
        self.copy = button("Guardar como…", self.save_copy, symbol="device-floppy", role="primary")
        actions.addWidget(self.copy)
        layout.addLayout(actions)
        self.view.setFocus()
        self.finished.connect(self.document.close)

    def switch_size(self, checked):
        self.fit.setText("Ampliar" if checked else "Página completa")
        self.view.setZoomMode(QPdfView.ZoomMode.FitInView if checked else QPdfView.ZoomMode.FitToWidth)

    def open_external(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path))):
            QMessageBox.information(self, "Visor de PDF", "No se pudo abrir el visor. Usa Guardar como para elegir una carpeta.")

    def save_copy(self):
        directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        filename, _ = QFileDialog.getSaveFileName(self, "Guardar el PDF del cliente", str(directory / self.path.name),
                                                  "Documento PDF (*.pdf)")
        if not filename:
            return
        path = Path(filename)
        if path.suffix.casefold() != ".pdf":
            QMessageBox.information(self, "Nombre del archivo", "Escribe un nombre terminado en .pdf.")
            return
        try:
            if path.resolve().is_relative_to(self.parent().storage_dir.resolve()):
                raise ValueError("El original ya está en Gestión. Elige otra carpeta para la copia.")
            data = self.source.data()
            destination = QSaveFile(str(path))
            if (not destination.open(QIODevice.OpenModeFlag.WriteOnly) or destination.write(data) != len(data)
                    or not destination.commit()):
                raise OSError("Elige otra carpeta o cierra la copia si está abierta.")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "No se pudo guardar la copia", str(exc))
            return
        self.message.setText(f"Copia guardada en {path}")
