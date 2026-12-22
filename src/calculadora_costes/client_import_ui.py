"""Dos decisiones explícitas antes de incorporar clientes a la agenda."""

from collections import Counter
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QDialog, QFileDialog, QPlainTextEdit,
                               QStackedWidget, QWidget)

from .client_import import FIELDS, apply_import, read_ebp_folder, read_source, review
from .management_ui import column, row, style_dialog
from .popups import Select
from .ui_widgets import CheckBox, DataTable, button, card, label, run_task, set_tone


class ClientImportDialog(QDialog):
    PAGE_SIZE = 100

    def __init__(self, window, path):
        super().__init__(window)
        self.window, self.business = window, window.business
        self.setWindowTitle("Importar clientes")
        self.resize(960, 715)
        style_dialog(self, window)
        self.source = None
        self.entries = []
        self.backup = None
        self.path = Path(path)
        compact, roomy = self.height() < 570, self.height() >= 700
        layout = column(self, 12 if compact else 24 if roomy else 18, 6 if compact else 14 if roomy else 10)
        self.heading = label("1. Comprueba las columnas", "pageTitle")
        layout.addWidget(self.heading)
        top = row()
        self.filename = label(self.path.name, "field", wrap=True)
        top.addWidget(self.filename, 1)
        self.sheets = Select()
        self.sheets.setAccessibleName("Hoja del Excel")
        self.sheets.activated.connect(lambda: self.load(self.sheets.currentText()))
        self.sheets.hide()
        top.addWidget(self.sheets)
        self.origin = Select()
        self.origin.setAccessibleName("Formato del listado de clientes")
        self.origin.addItems(["Listado general", "EBP · Clientes"])
        self.origin.activated.connect(self.map_columns)
        self.origin.setEnabled(False)
        top.addWidget(self.origin)
        self.change_file = button("Otro archivo…", self.choose_file, symbol="folder", role="small")
        top.addWidget(self.change_file)
        layout.addLayout(top)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        first = card()
        content = column(first, 12 if compact else 20 if roomy else 16, 8 if compact else 14 if roomy else 10)
        self.instructions = label("Relaciona cada columna con un dato de la ficha. Solo es obligatorio el nombre.", "field", wrap=True)
        content.addWidget(self.instructions)
        self.attachments = QWidget()
        links = row(self.attachments)
        links.addWidget(label("Otros ficheros de EBP (opcional)", "field"), 1)
        self.link_buttons = {}
        for section in ("Direcciones", "Contactos"):
            control = button("", lambda _=False, key=section: self.attach(key), role="small")
            self.link_buttons[section] = control
            links.addWidget(control)
        self.attachments.hide()
        content.addWidget(self.attachments)
        self.columns = DataTable([("Columna del archivo", 210), ("Ejemplo de la primera fila", 290), ("Guardar en", 272)], stretch=1, strong=0)
        self.columns.setAccessibleName("Asignar columnas del archivo a datos de clientes")
        self.columns.verticalHeader().setDefaultSectionSize(44)
        content.addWidget(self.columns, 1)
        self.hint = label("", "muted", wrap=True)
        content.addWidget(self.hint)
        self.stack.addWidget(first)

        second = card()
        content = column(second, 10 if compact else 20 if roomy else 16, 4 if compact else 12 if roomy else 8)
        self.counts = label("", "section", wrap=True)
        content.addWidget(self.counts)
        filters = row()
        self.filter = Select()
        self.filter.setAccessibleName("Filtrar las filas del archivo")
        for caption, status in (("Todas las filas", ""), ("Solo para revisar", "Revisar"), ("Solo nuevos", "Nuevo"),
                                ("Solo con cambios", "Cambio"), ("Sin cambios", "Sin cambios")):
            self.filter.addItem(caption, status)
        self.filter.currentIndexChanged.connect(self.filter_entries)
        filters.addWidget(self.filter)
        filters.addStretch()
        self.prev = button("Anterior", lambda: self.display_page(self.page-1), role="small")
        self.next = button("Siguiente", lambda: self.display_page(self.page+1), role="small")
        self.interval = label("", "muted")
        for widget in (self.prev, self.interval, self.next):
            filters.addWidget(widget)
        content.addLayout(filters)
        self.table = DataTable([("Fila", 60), ("Cliente", 212), ("Decisión", 138), ("Motivo o campos que cambian", 335)], stretch=1, status=2, strong=1)
        self.table.setAccessibleName("Revisión de los clientes antes de importar")
        self.table.setMinimumHeight(78)
        self.columns.setMinimumHeight(82)
        self.table.itemSelectionChanged.connect(self.describe)
        content.addWidget(self.table, 1)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setAccessibleName("Detalle de la fila seleccionada")
        self.detail.setFixedHeight(52 if compact else 82)
        content.addWidget(self.detail)
        self.update_box = CheckBox("Actualizar también las fichas que coinciden")
        self.update_box.toggled.connect(self.count_selected)
        content.addWidget(self.update_box)
        self.protection = label("Se hará una copia antes de guardar. Las filas «Revisar» se omiten y las celdas vacías conservan el dato anterior.", "muted", wrap=True)
        content.addWidget(self.protection)
        self.stack.addWidget(second)
        self.message = label("", "expenseStrong", wrap=True)
        self.message.setMaximumHeight(48 if compact else 90)
        layout.addWidget(self.message)
        bottom = row()
        self.back = button("Volver", self.go_back)
        self.report = button("Guardar incidencias…", self.export_issues, role="small")
        bottom.addWidget(self.back)
        bottom.addWidget(self.report)
        bottom.addStretch()
        self.cancel = button("Cancelar", self.reject)
        self.proceed = button("Revisar clientes", self.advance, role="primary")
        for control in (self.back, self.report, self.proceed):
            control.setAutoDefault(False)
        self.cancel.setAutoDefault(False)
        bottom.addWidget(self.cancel)
        bottom.addWidget(self.proceed)
        layout.addLayout(bottom)
        self.go_back()
        QTimer.singleShot(0, self.load)

    @staticmethod
    def select_file(parent):
        chosen, _ = QFileDialog.getOpenFileName(parent, "Elige el listado de clientes", "",
                    "Listados de clientes (*.xlsx *.csv *.tsv *.txt *.json)")
        return chosen

    def choose_file(self):
        path = self.select_file(self)
        if path:
            self.path = Path(path)
            self.load()

    def load(self, sheet=None):
        self.message.clear()
        self.source = None
        self.attachments.hide()
        self.origin.setEnabled(False)
        self.columns.setRowCount(0)
        self.sheets.hide()
        self.filename.setText(self.path.name)
        self.proceed.setEnabled(False)
        self.hint.clear()
        available = []
        try:
            reader = read_ebp_folder if self.path.is_dir() else read_source
            self.source = run_task(self, "Leyendo el listado de clientes…",
                                   lambda: reader(self.path, sheet, available_sheets=available))
        except (OSError, ValueError, RuntimeError) as exc:
            self.message.setText(str(exc))
            self.sheets.clear()
            self.sheets.addItems(available)
            if sheet:
                self.sheets.setCurrentText(sheet)
            self.sheets.setVisible(len(available) > 1)
            if len(available) > 1:
                self.hint.setText("Prueba con otra hoja del Excel en el desplegable superior.")
            return
        data = self.source
        self.sheets.clear()
        self.sheets.addItems(data.sheets)
        self.sheets.setCurrentText(data.sheet)
        self.sheets.setVisible(len(data.sheets) > 1)
        self.filename.setText(f"{self.path.name}   ·   {len(data.rows):,} filas".replace(",", "."))
        self.origin.setCurrentIndex(1 if data.from_ebp else 0)
        self.map_columns()

    def map_columns(self, *_):
        data = self.source
        use_ebp = self.origin.currentIndex() == 1
        self.attachments.setVisible(use_ebp)
        self.instructions.setText("EBP · Comprueba el código de cliente y la dirección de facturación. Los anexos se enlazan por código."
                                  if use_ebp else "Relaciona cada columna con un dato de la ficha. Solo es obligatorio el nombre.")
        self.columns.setRowCount(0)
        self.columns.fill([(h, data.rows[0][1][i], "") for i, h in enumerate(data.headers)], list(range(len(data.headers))))
        for i, key in enumerate(data.guess(use_ebp)):
            combo = Select(flat=True)
            combo.setAccessibleName("Guardar la columna " + data.headers[i] + " en")
            for name, caption in FIELDS.items():
                combo.addItem(caption, name)
            combo.setCurrentIndex(combo.findData(key))
            self.columns.setCellWidget(i, 2, combo)
            combo.currentIndexChanged.connect(self.show_hint)
        self.show_hint()
        self.proceed.setEnabled(True)

    def attach(self, section):
        if section in self.source.related:
            del self.source.related[section]
        else:
            path, _ = QFileDialog.getOpenFileName(self, f"EBP · {section} con código de cliente", str(self.path.parent),
                                                   "Listados (*.csv *.txt *.tsv *.xlsx)")
            if not path:
                return
            try:
                linked = run_task(self, "Leyendo los datos de EBP…", lambda: read_source(path))
                self.source.related[section] = linked
                self.link_buttons[section].setToolTip(Path(path).name)
            except RuntimeError as exc:
                self.message.setText(str(exc))
                return
        self.show_hint()

    def column_mapping(self):
        return [self.columns.cellWidget(i, 2).currentData() for i in range(self.columns.rowCount())]

    def show_hint(self, *_):
        mapping = self.column_mapping()
        self.origin.setEnabled(not self.source.related)
        for key, control in self.link_buttons.items():
            data = self.source.related.get(key)
            control.setText(f"Quitar {key.lower()} ({len(data.rows)})" if data else f"Añadir {key.lower()}…")
            if not data:
                control.setToolTip("Se conservarán todos los campos de este listado en la ficha.")
        hints = ["Si faltan datos de pago, los clientes nuevos usarán transferencia y 60 días."]
        if self.origin.currentIndex() == 1 and not {"active", "ebp_state", "ebp_block"}.intersection(mapping):
            hints.append("Sin columna de estado, las altas quedarán activas.")
        if "extra" in mapping:
            hints.append("Los datos adicionales se verán en la ficha. Elige «No importar» para excluir una columna.")
        if "skip" in mapping:
            hints.append(f"Columnas excluidas: {mapping.count('skip')}.")
        self.hint.setText(" ".join(hints))
        self.message.clear()

    def go_back(self):
        self.stack.setCurrentIndex(0)
        self.heading.setText("1. Comprueba las columnas")
        self.change_file.show()
        self.origin.show()
        self.sheets.setEnabled(True)
        self.report.hide()
        self.back.hide()
        self.message.clear()
        self.proceed.setText("Revisar clientes")
        self.proceed.setEnabled(self.source is not None)

    def advance(self):
        if self.backup:
            self.accept()
            return
        if not self.proceed.isEnabled():
            return
        self.message.clear()
        try:
            if self.stack.currentIndex() == 0:
                self.mapping = self.column_mapping()
                self.entries = run_task(self, "Comprobando coincidencias…",
                    lambda: review(self.source, self.mapping, self.business.contacts()))
                self.show_preview()
            else:
                update = self.update_box.isChecked()
                self.backup = run_task(self, "Creando la copia y guardando las fichas…",
                    lambda: apply_import(self.business, self.source, self.mapping, self.entries,
                                         update=update, catalog=self.window.catalog_path))
                self.finish(update)
        except (OSError, ValueError, RuntimeError) as exc:
            self.message.setText(str(exc))

    def show_preview(self):
        self.stack.setCurrentIndex(1)
        self.heading.setText("2. Revisa antes de guardar")
        self.sheets.setEnabled(False)
        self.change_file.hide()
        self.origin.hide()
        self.back.show()
        counts = Counter(entry.status for entry in self.entries)
        inactive = sum(e.status == "Nuevo" and not e.values["active"] for e in self.entries)
        self.counts.setText(f"Nuevos {counts['Nuevo']}     Con cambios {counts['Cambio']}     Sin cambios {counts['Sin cambios']}     "
                            f"Revisar {counts['Revisar']}" + (f"     Altas inactivas {inactive}" if inactive else ""))
        self.report.setVisible(bool(counts["Revisar"]))
        self.update_box.setVisible(bool(counts["Cambio"]))
        self.update_box.blockSignals(True)
        self.update_box.setChecked(False)
        self.update_box.blockSignals(False)
        self.filter.blockSignals(True)
        self.filter.setCurrentIndex(0)
        self.filter.blockSignals(False)
        self.filter_entries()
        self.count_selected(refresh=False)

    def count_selected(self, *_, refresh=True):
        update = self.update_box.isChecked()
        self.number = sum(e.included(update) for e in self.entries)
        self.proceed.setText(f"Importar {self.number} " + ("cliente" if self.number == 1 else "clientes") if self.number else "Sin fichas para importar")
        self.proceed.setEnabled(bool(self.number))
        if refresh:
            selected = self.table.currentRow()
            self.display_page(self.page)
            if selected > 0:
                self.table.selectRow(selected)

    def filter_entries(self, *_):
        status = self.filter.currentData()
        self.filtered = [entry for entry in self.entries if not status or entry.status == status]
        self.display_page(0)

    def display_page(self, page):
        self.page = page
        start = page * self.PAGE_SIZE
        entries = self.filtered[start:start+self.PAGE_SIZE]
        self.prev.setEnabled(page > 0)
        self.next.setEnabled(start + len(entries) < len(self.filtered))
        self.prev.setVisible(len(self.filtered) > self.PAGE_SIZE)
        self.next.setVisible(len(self.filtered) > self.PAGE_SIZE)
        self.interval.setText(f"{start+1}–{start+len(entries)} de {len(self.filtered)}" if entries else "Sin coincidencias")
        def action(entry):
            if entry.status == "Cambio":
                if self.update_box.isChecked():
                    return "Actualizado" if self.backup else "Actualizar"
                return "Omitido" if self.backup else "Omitir cambio"
            return "Creado" if self.backup and entry.status == "Nuevo" else entry.status
        self.table.fill([(e.row, e.values.get("name", "") or "Sin nombre", action(e), e.note) for e in entries],
                        list(range(start, start+len(entries))))
        self.detail.clear()
        if entries:
            self.table.selectRow(0)

    def describe(self):
        index = self.table.selected_id()
        if index is None or index >= len(self.filtered):
            return
        entry = self.filtered[index]
        values = ["Ficha creada." if self.backup and entry.status == "Nuevo" else entry.note]
        for key, value in entry.values.items():
            previous = (entry.before or {}).get(key)
            if value == "" or (entry.before and previous == value):
                continue
            if key == "extra":
                for field, info in value.items():
                    old_value = (previous or {}).get(field)
                    if old_value != info:
                        values.append(f"{field}: " + (f"{old_value} → " if old_value else "") + str(info))
            else:
                if key == "active":
                    value = "Sí" if value else "No"
                    previous = "Sí" if previous else "No"
                values.append(f"{FIELDS[key]}: " + (f"{previous} → " if entry.before else "") + str(value))
        self.detail.setPlainText("   ·   ".join(values))

    def finish(self, update):
        self.heading.setText("Clientes guardados")
        self.back.hide()
        self.cancel.hide()
        self.update_box.hide()
        self.proceed.setText("Ver clientes")
        self.proceed.setDefault(True)
        self.protection.setText(f"Importados {self.number} de {len(self.entries)}. La copia anterior está en Mis datos y copias.")
        set_tone(self.protection, "ok")
        self.protection.setToolTip(str(self.backup))
        self.counts.setText(f"Altas {sum(e.status=='Nuevo' for e in self.entries)}     "
                            f"Actualizaciones {sum(e.status=='Cambio' and update for e in self.entries)}     "
                            f"Sin modificar {len(self.entries)-self.number}")
        self.filter.setCurrentIndex(1 if any(e.status=="Revisar" for e in self.entries) else 0)
        self.filter_entries()

    def export_issues(self):
        destination, _ = QFileDialog.getSaveFileName(self, "Guardar incidencias", "Filas para revisar.txt", "Texto (*.txt)")
        if destination:
            try:
                lines = [f"Fila {e.row} — {e.note}" for e in self.entries if e.status == "Revisar"]
                Path(destination).write_text("\n".join(lines)+"\n", encoding="utf-8-sig")
                self.message.setText("Incidencias guardadas. Se incluyen los números de fila y los motivos.")
            except OSError as exc:
                self.message.setText(f"No se pudo guardar el informe. {exc}")
