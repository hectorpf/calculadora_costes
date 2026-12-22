"""Acceso a los datos del usuario y a las copias de seguridad de este equipo."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox, QScrollArea, QWidget

from .backup import create_backup, empty_installation, restore_backup
from .management_ui import column, notice, row, style_dialog
from .ui_widgets import button, card, label, run_task


class DataDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Mis datos y copias")
        self.resize(695, 650)
        style_dialog(self, window)
        layout = column(self, 28, 14)
        layout.addWidget(label("Mis datos y copias", "pageTitle"))
        body = QWidget()
        content = column(body, spacing=16)
        content.setContentsMargins(0, 0, 12, 0)
        folder = card()
        info = column(folder, 20)
        info.addWidget(label("En este ordenador", "section"))
        location = label(f"Tus documentos y fichas están en la carpeta «{window.storage_dir.name}».", "subtitle", wrap=True)
        location.setToolTip(str(window.storage_dir.resolve()))
        info.addWidget(location)
        buttons = row()
        buttons.addWidget(button("Abrir carpeta de datos", window.open_output, symbol="folder"))
        self.local = window.storage_dir / "copias"
        automatic = button("Copias automáticas", lambda: self.open_folder(self.local), symbol="database")
        automatic.setEnabled(self.local.is_dir())
        buttons.addWidget(automatic)
        buttons.addStretch()
        info.addLayout(buttons)
        content.addWidget(folder)
        backup = card()
        copy = column(backup, 20)
        copy.addWidget(label("Copia de seguridad", "section"))
        copy.addWidget(label("Incluye clientes, presupuestos guardados, facturas, cobros, gastos y el Excel de tarifas. "
                             "Elige un disco externo o una carpeta segura de la empresa.", "subtitle", wrap=True))
        copy.addWidget(label("Antes de importar clientes se guarda una copia automática en este equipo.", "muted", wrap=True))
        self.create = button("Crear copia en otra carpeta…", self.save, symbol="device-floppy", role="primary")
        copy.addWidget(self.create, alignment=Qt.AlignmentFlag.AlignLeft)
        if empty_installation(window.business):
            self.recover = button("Recuperar copia de otro equipo…", self.restore, symbol="folder")
            copy.addWidget(self.recover, alignment=Qt.AlignmentFlag.AlignLeft)
        else:
            copy.addWidget(label("Para recuperar una copia, abre Gestión en una instalación vacía.", "muted", wrap=True))
        content.addWidget(backup)
        prices = card()
        catalog = column(prices, 20)
        content.addWidget(prices)
        catalog.addWidget(label("Catálogo de precios", "section"))
        catalog.addWidget(label(window.catalog_path.name + (" · Tarifas de ejemplo" if window.using_sample else ""),
                                "subtitle", wrap=True))
        catalog.addWidget(label("La serie de facturas es DEMO. Revisa las tarifas y los datos de la empresa antes de usar documentos reales.",
                                "expenseText", wrap=True))
        content.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        self.message = label("", "success", wrap=True)
        layout.addWidget(self.message)
        bottom = row()
        self.show_saved = button("Ver copia", lambda: self.open_folder(self.saved.parent), symbol="folder")
        self.show_saved.hide()
        bottom.addWidget(self.show_saved)
        bottom.addStretch()
        bottom.addWidget(button("Cerrar", self.accept))
        layout.addLayout(bottom)

    def open_folder(self, path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
            notice(self.message, "No se pudo abrir la carpeta. Comprueba que sigues teniendo acceso.", error=True)

    def restore(self):
        window = self.window
        if window.lines or window.customer.text().strip() or window.title.text().strip() or window.quantity.text():
            notice(self.message, "Termina el presupuesto en curso antes de recuperar una copia.", error=True)
            return
        path, _ = QFileDialog.getOpenFileName(self, "Elige la copia de Gestión", "", "Copia de Gestión (*.zip)")
        if not path:
            return
        question = QMessageBox(self)
        question.setWindowTitle("Recuperar la copia en este equipo")
        question.setText("Se comprobarán los datos y se abrirán al volver a iniciar Gestión. "
                         "Cierra las demás ventanas de Gestión antes de continuar.")
        question.setInformativeText(f"Usa solo copias de tu empresa.\n{Path(path).name}")
        recover = question.addButton("Recuperar copia", QMessageBox.ButtonRole.AcceptRole)
        cancel = question.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        question.setDefaultButton(cancel)
        question.setEscapeButton(cancel)
        question.exec()
        if question.clickedButton() is not recover:
            return
        try:
            clients, budgets, invoices = run_task(self, "Comprobando y recuperando los datos…",
                lambda: restore_backup(path, window.business, window.project_root))
        except RuntimeError as exc:
            notice(self.message, f"No se ha recuperado la copia. {exc}", error=True)
            return
        QMessageBox.information(self, "Copia recuperada",
            f"Clientes {clients}   ·   Presupuestos {budgets}   ·   Facturas {invoices}\n"
            "Gestión se cerrará. Vuelve a abrirla para trabajar con estos datos.")
        self.accept()
        window.close()

    def save(self):
        target = QFileDialog.getExistingDirectory(self, "Dónde guardar la copia",
                     QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        if not target:
            return
        self.show_saved.hide()
        def copy():
            with self.window.business.connection(write=True):
                return create_backup(self.window.business, Path(target), self.window.catalog_path)
        try:
            self.saved = run_task(self, "Guardando y comprobando la copia…", copy)
            notice(self.message, f"Copia verificada. {self.saved}")
            self.show_saved.show()
        except RuntimeError as exc:
            notice(self.message, f"No se ha completado la copia. {exc}", error=True)
