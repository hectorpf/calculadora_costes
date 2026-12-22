"""Pantallas Qt de clientes, cartera y resumen mensual; reutilizan el diseño corporativo."""

import sqlite3
from datetime import date
from decimal import Decimal

from PySide6.QtCore import QDate, QEvent, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QDesktopServices, QFontMetrics, QPainter, QPainterPath, QPen, QStandardItem, QStandardItemModel,
)
from PySide6.QtWidgets import (
    QApplication, QComboBox, QCompleter, QDialog, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QScrollArea, QSpinBox,
    QTabWidget, QVBoxLayout, QWidget,
)

from .business import CATEGORIES, euros, month_start, month_end, nif_key, search_key
from .calculator import format_money, parse_decimal
from .finance import customer_key, invoice_rows, monthly_report
from .invoice import display_date, invoice_totals
from .invoice_ui import InvoiceDialog
from .theme import TYPE, color, stylesheet, typeface
from .popups import INSET, ROW, DateField, Dropdown, OptionList, Popover, Select
from .ui_widgets import (
    CheckBox, DataTable, Stats, button, card, clearable, icon, label, page_header, segments, set_property, set_tone, tidy_form,
)

ERRORS = (OSError, ValueError, RuntimeError, sqlite3.Error)
MONTHS = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre")
STATES = {"Pendiente": "Por cobrar", "Parcial": "Cobro parcial", "Pagada": "Cobrada", "Vencida": "Vencida"}


def month_caption(value):
    return f"{MONTHS[int(value[5:7])-1]} de {value[:4]}"


def notice(widget, text, *, error=False):
    set_tone(widget, "bad" if error else "ok")
    widget.setText(text)


def confirm_removal(parent, text):
    dialog = QMessageBox(parent)
    dialog.setWindowTitle("Confirmar retirada")
    dialog.setText(text)
    dialog.setIcon(QMessageBox.Icon.Question)
    remove = dialog.addButton("Retirar movimiento", QMessageBox.ButtonRole.DestructiveRole)
    cancel = dialog.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(cancel)
    dialog.setEscapeButton(cancel)
    dialog.exec()
    return dialog.clickedButton() is remove


def column(parent=None, margin=0, spacing=10):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return layout


def row(parent=None, spacing=10):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def date_control(value=None, *, actual=False):
    widget = DateField(QDate.fromString(value or date.today().isoformat(), "yyyy-MM-dd"))
    if actual:
        widget.setMaximumDate(QDate.currentDate())
    return widget


def date_text(widget):
    return widget.date().toString("yyyy-MM-dd")


def style_dialog(dialog, parent):
    # Los diálogos heredan el tema de su ventana. Los que se abren sueltos lo cargan aquí.
    if parent is None:
        dialog.setStyleSheet(stylesheet())
    area = QApplication.primaryScreen().availableGeometry()
    dialog.resize(min(dialog.width(), area.width()-30), min(dialog.height(), area.height()-45))


class SearchCompleter(QCompleter):
    def splitPath(self, path):
        return [search_key(path)]

    def pathFromIndex(self, index):
        return index.data(Qt.ItemDataRole.DisplayRole)


class SearchCombo(Dropdown):
    """Un clic permite buscar otra opción sin mezclarla con la elegida."""
    def __init__(self):
        super().__init__()
        self.setEditable(True)
        self.lineEdit().installEventFilter(self)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.view().setUniformItemSizes(True)
        completer = SearchCompleter(self.model(), self)
        completer.setCompletionRole(Qt.ItemDataRole.UserRole + 1)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.results = OptionList()
        completer.setPopup(self.results)
        # QCompleter pone su propio dibujo y quiere una ventana suelta: los resultados salen en la misma hoja que la lista.
        self.results.restyle()
        self.results.host = self.found = Popover(self, self.results)
        self.results.opener = self._show_results
        self.setCompleter(completer)

    def _show_results(self):
        self.results.needle, height = search_key(self.lineEdit().text()), self.results.tall()
        if self.found.isVisible():
            self.found.resize_to(height)
        else:
            self.found.open(QSize(max(self.width() - 2*INSET, 330), height), min(height, ROW*4) + 2*INSET)

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.MouseButtonRelease and watched is self.lineEdit()
                and event.button() == Qt.MouseButton.LeftButton and not event.modifiers()
                and not watched.hasSelectedText() and self.has_selection()):
            watched.selectAll()
        return super().eventFilter(watched, event)

    def has_selection(self):
        return self.currentIndex() >= 0 and self.currentText() == self.itemText(self.currentIndex())


class ContactCombo(SearchCombo):
    """Desplegable editable compatible con el campo de cliente del presupuesto."""
    def __init__(self, business):
        super().__init__()
        self.business = business
        self.setMinimumContentsLength(9)
        self.lineEdit().setPlaceholderText("Nombre, NIF o código")
        self.lineEdit().setMaxLength(260)
        clearable(self.lineEdit())
        self._exact = {}
        self._revision = None
        self.currentIndexChanged.connect(self.show_name)
        self.activated.connect(self.show_name)
        self.refresh()

    # Qt intenta medir todos los nombres al calcular el ancho con la hoja de estilos.
    def sizeHint(self):
        return QSize(205, max(36, self.fontMetrics().height() + 16))

    def minimumSizeHint(self):
        return QSize(116, self.sizeHint().height())

    def show_name(self, *_):
        self.lineEdit().setCursorPosition(0)
        self.setToolTip(self.currentText() if self.has_selection() else "Busca por nombre, NIF o código.")

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self.has_selection():
            self.show_name()

    @property
    def textChanged(self):
        return self.currentTextChanged

    def text(self):
        if self.has_selection():
            return self.currentData(Qt.ItemDataRole.UserRole + 2)
        return self.currentText()

    def setText(self, value):
        self.setCurrentIndex(-1)
        self.setEditText(value)
        self.lineEdit().setCursorPosition(0)

    def clear(self):
        self.setText("")

    def matching_row(self):
        if self.has_selection():
            return self.currentIndex()
        return self._exact.get(self.currentText().strip().casefold())

    def match_warning(self):
        index = self.matching_row()
        if index == -1:
            return "Cliente inactivo. Revisa su ficha en Clientes antes de presupuestar."
        if index == -2:
            return "Hay varias coincidencias. Elige la ficha correcta en Clientes."
        return ""

    def matches_contact(self):
        index = self.matching_row()
        return index is not None and index >= 0

    def choose_exact_match(self):
        if not self.has_selection() and self.matches_contact():
            self.setCurrentIndex(self.matching_row())
            self.setEditText(self.itemText(self.currentIndex()))
            self.show_name()

    def selected_contact(self):
        index = self.matching_row()
        return self.business.contact(self.itemData(index)) if index is not None and index >= 0 else None

    def refresh(self):
        revision = self.business.path.stat().st_mtime_ns
        if self._revision == revision:
            return
        value = self.text()
        contact_id = self.currentData() if self.has_selection() else None
        model = QStandardItemModel(self)
        exact = {}
        # Los inactivos se reconocen al teclear, pero no se ofrecen para nuevos trabajos.
        for cid, name, code, nif, erp_id, active in self.business.contact_choices():
            index = model.rowCount() if active else -1
            for key in {part.casefold() for part in (name, code, nif, nif_key(nif), erp_id) if part}:
                exact[key] = -2 if key in exact else index
            if not active:
                continue
            caption = " · ".join(part for part in (name, code, nif) if part)
            item = QStandardItem(caption)
            item.setData(cid, Qt.ItemDataRole.UserRole)
            item.setData(search_key(caption + " " + erp_id), Qt.ItemDataRole.UserRole + 1)
            item.setData(name, Qt.ItemDataRole.UserRole + 2)
            model.appendRow(item)
        self.blockSignals(True)
        self.setModel(model)
        self._revision, self._exact = revision, exact
        index = self.findData(contact_id) if contact_id else -1
        self.setCurrentIndex(index)
        if index < 0:
            self.setEditText(value)
        self.blockSignals(False)
        self.show_name()
        if self.text() != value:
            # Al renombrar la ficha también cambia el destinatario del presupuesto abierto.
            self.currentTextChanged.emit(self.currentText())


class ContactDialog(QDialog):
    def __init__(self, business, parent=None, contact=None, *, quick=False):
        super().__init__(parent)
        self.business, self.contact = business, contact or {}
        self.result_contact = None
        self.quick = quick
        title = "Ficha de cliente" if self.contact.get("id") else "Nuevo cliente"
        self.setWindowTitle(title)
        self.resize(670, 790 if self.contact.get("erp_id") or self.contact.get("extra") else 715)
        style_dialog(self, parent)
        layout = column(self, 28, 14)
        layout.addLayout(page_header(label(title, "pageTitle"), label(
            "Basta el nombre. La ficha quedará en Clientes para el próximo trabajo." if quick else
            "Para presupuestar basta el nombre. Para facturar, añade el NIF y la dirección.", "muted", wrap=True)))
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.setContentsMargins(2, 6, 12, 6)
        self.fields = {}
        for key, caption in (("name", "Nombre o razón social *"), ("nif", "CIF/NIF"), ("code", "Código cliente"),
                             ("address", "Dirección completa"), ("email", "Correo electrónico"), ("phone", "Teléfono"),
                             ("payment_method", "Forma de pago")):
            control = QPlainTextEdit() if key == "address" else QLineEdit()
            if key == "address":
                control.setMaximumHeight(75)
                control.setPlainText(self.contact.get(key, ""))
            else:
                control.setText(self.contact.get(key, "Transferencia" if key == "payment_method" else ""))
            control.setAccessibleName(caption)
            form.addRow(caption, control)
            self.fields[key] = control
        self.days = QSpinBox()
        self.days.setAccessibleName("Plazo de pago en días")
        self.days.setRange(0, 730)
        self.days.setSuffix(" días")
        self.days.setValue(self.contact.get("payment_days", 60))
        form.addRow("Plazo de pago", self.days)
        presets = row()
        for days in (0, 60, 90, 120):
            presets.addWidget(button(f"{days} días", lambda _=False, n=days: self.days.setValue(n), role="small"), 1)
        form.addRow("", presets)
        self.active = CheckBox("Cliente activo para presupuestar")
        self.active.setChecked(bool(self.contact.get("active", True)))
        form.addRow("", self.active)
        tidy_form(form)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(form_widget)
        if quick:
            self.more = more = button("Añadir datos de contacto y facturación", role="small", symbol="plus")
            more.setCheckable(True)
            more.setAutoDefault(False)

            def expand(show):
                for position in range(1, form.rowCount()):
                    form.setRowVisible(position, show)
                form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows if show else QFormLayout.RowWrapPolicy.WrapAllRows)
                tidy_form(form)
                more.setText("Ocultar datos opcionales" if show else "Añadir datos de contacto y facturación")
                more.setIcon(icon("minus" if show else "plus"))
                area = self.screen().availableGeometry()
                self.resize(min(670 if show else 575, area.width()-30), min(760 if show else 340, area.height()-50))
                if self.isVisible():
                    self.move(area.center() - self.rect().center())

            more.toggled.connect(expand)
            expand(False)
        if self.contact.get("erp_id") or self.contact.get("extra"):
            self.tabs = QTabWidget()
            self.tabs.setAccessibleName("Información del cliente")
            self.tabs.addTab(scroll, "Ficha principal")
            extra = dict(self.contact.get("extra", {}))
            associated = []
            for group, singular in (("Contactos", "Contacto"), ("Direcciones", "Dirección")):
                prefix = f"EBP · {group} · "
                for key in list(extra):
                    if key.startswith(prefix):
                        associated.append(f"{singular} {key[len(prefix):]}\n" + extra.pop(key).replace(" · ", "\n"))
            if self.contact.get("erp_id"):
                extra = {"ID del ERP": self.contact["erp_id"], **extra}
            for title, lines in (("Contactos y direcciones", associated),
                                 ("Datos del ERP", [f"{key} · {value}" for key, value in extra.items()])):
                if not lines:
                    continue
                panel = QWidget()
                content = column(panel, 15)
                content.addWidget(label(self.contact["name"], "section", wrap=True))
                content.addWidget(label("Información importada de solo lectura. Puedes seleccionarla y copiarla.", "muted", wrap=True))
                source = QPlainTextEdit("\n\n".join(lines))
                source.setAccessibleName(title)
                source.setReadOnly(True)
                content.addWidget(source, 1)
                self.tabs.addTab(panel, title)
            layout.addWidget(self.tabs, 1)
        else:
            layout.addWidget(scroll, 1)
            if quick:
                layout.addWidget(more, alignment=Qt.AlignmentFlag.AlignLeft)
        self.message = label("", "expenseText", wrap=True)
        self.message.hide()
        layout.addWidget(self.message)
        actions = row()
        actions.addStretch()
        actions.addWidget(button("Cancelar", self.reject))
        save_button = button("Guardar y usar" if quick else "Guardar cliente", self.save, symbol="device-floppy", role="primary")
        save_button.setDefault(True)
        actions.addWidget(save_button)
        self.fields["name"].setFocus()
        layout.addLayout(actions)

    def save(self):
        value = {key: control.toPlainText() if key == "address" else control.text() for key, control in self.fields.items()}
        value.update(payment_days=self.days.value(), active=self.active.isChecked())
        try:
            if self.quick and value["name"].strip() and not (value["nif"].strip() or value["code"].strip()):
                key = search_key(value["name"])
                matches = [c for c in self.business.contact_choices() if search_key(c["name"]) == key]
                if matches:
                    if len(matches) == 1 and matches[0]["active"]:
                        found = matches[0]
                        caption = " · ".join(filter(None, (found["name"], found["code"], found["nif"])))
                        question = QMessageBox(self)
                        question.setWindowTitle("El cliente ya figura en la agenda")
                        question.setTextFormat(Qt.TextFormat.PlainText)
                        question.setText(f"Ya hay una ficha con ese nombre.\n\n{caption}")
                        question.setInformativeText("Si usas esa ficha, se conservan sus datos y se descartan los que acabas de escribir.")
                        use = question.addButton("Usar ficha existente", QMessageBox.ButtonRole.AcceptRole)
                        back = question.addButton("Seguir editando", QMessageBox.ButtonRole.RejectRole)
                        question.setDefaultButton(back)
                        question.exec()
                        if question.clickedButton() is use:
                            self.result_contact = self.business.contact(found["id"])
                            if self.result_contact and self.result_contact["active"]:
                                self.accept()
                                return
                    raise ValueError("Nombre ya registrado. Busca la ficha en Clientes o añade un NIF o código distinto.")
            self.result_contact = self.business.save_contact(value, self.contact.get("id"))
            self.accept()
        except ERRORS as exc:
            self.message.setText(str(exc))
            self.message.show()
            if not self.fields["name"].text().strip():
                self.fields["name"].setFocus()


class ContactsPage(QWidget):
    PAGE_SIZE = 100

    def __init__(self, window):
        super().__init__()
        self.window, self.business = window, window.business
        layout = column(self, 18, 16)
        self.count = label("", "subtitle")
        self.import_button = button("Importar clientes", symbol="file-spreadsheet")
        sources = QMenu(self.import_button)
        sources.addAction("Elegir un archivo…", self.import_contacts)
        sources.addAction("Elegir la carpeta de EBP…", self.import_ebp_folder)
        self.import_button.setMenu(sources)
        layout.addLayout(page_header(label("Clientes", "pageTitle"), self.count, (
            self.import_button, button("Nuevo cliente", self.new_contact, symbol="plus", role="primary"))))
        self.notice = label("", "success", wrap=True)
        self.notice.hide()
        layout.addWidget(self.notice)
        panel = card()
        content = self.content = column(panel, 20, 14)
        controls = row()
        self.search = QLineEdit()
        self.search.setProperty("role", "search")
        self.search.addAction(icon("search", "muted", 16), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Nombre, NIF, código, contacto, teléfono o correo…")
        self.search.setAccessibleName("Buscar cliente por nombre, NIF, código, teléfono o correo")
        clearable(self.search)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.edit_contact)
        controls.addWidget(self.search, 1)
        self.active_filter = Select()
        self.active_filter.setAccessibleName("Mostrar clientes activos o inactivos")
        self.active_filter.addItems(["Todos", "Activos", "Inactivos"])
        self.active_filter.currentIndexChanged.connect(self.filter)
        controls.addWidget(self.active_filter)
        self.prev = button("Anterior", lambda: self.display_page(self.page-1), role="small")
        self.next = button("Siguiente", lambda: self.display_page(self.page+1), role="small")
        controls.addWidget(self.prev)
        controls.addWidget(self.next)
        content.addLayout(controls)
        self.table = DataTable([("Cliente", 270), ("CIF/NIF", 130), ("Código", 101), ("Teléfono", 143), ("Plazo", 90), ("Estado", 100)], status=5, strong=0)
        self.table.setAccessibleName("Clientes. Pulsa Intro para abrir la ficha")
        self.table.doubleClicked.connect(self.edit_contact)
        self.empty = self.table.set_empty("user")
        content.addWidget(self.table, 1)
        self.detail = label("", "muted", wrap=True)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        content.addWidget(self.detail)
        actions = row()
        self.edit_button = button("Ver ficha", self.edit_contact, symbol="user")
        self.new_budget = button("Hacer presupuesto", self.make_budget, symbol="plus", role="primary")
        self.history_button = button("Presupuestos", self.show_history, symbol="folder")
        self.invoices_button = button("Facturas y cobros", self.show_invoices, symbol="notes")
        for control in (self.new_budget, self.edit_button, self.history_button, self.invoices_button):
            actions.addWidget(control)
        actions.addStretch()
        content.addLayout(actions)
        layout.addWidget(panel, 1)
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.shown = []

    def refresh(self, selected_id=None):
        self.contacts = self.business.contacts()
        self.searches = [search_key(" ".join([c[k] for k in ("name", "nif", "code", "erp_id", "phone", "email", "address")]
                                            + list(c["extra"].values()))) for c in self.contacts]
        self.filter(selected_id=selected_id or self.table.selected_id())

    def filter(self, *_, selected_id=None):
        query, mode = search_key(self.search.text()), self.active_filter.currentIndex()
        self.filtered = [c for c, terms in zip(self.contacts, self.searches)
                         if query in terms and (not mode or bool(c["active"]) == (mode == 1))]
        selected = next((i for i, c in enumerate(self.filtered) if c["id"] == selected_id), 0)
        self.display_page(selected // self.PAGE_SIZE, selected % self.PAGE_SIZE)

    def display_page(self, page, selected=0):
        self.page = page
        start = page * self.PAGE_SIZE
        self.shown = self.filtered[start:start+self.PAGE_SIZE]
        total = len(self.filtered)
        caption = "1 cliente" if total == 1 else f"{total} clientes" if total else "Sin resultados"
        self.count.setText(f"{start+1}–{start+len(self.shown)} de {caption}" if total > self.PAGE_SIZE else caption)
        self.prev.setVisible(len(self.filtered) > self.PAGE_SIZE)
        self.next.setVisible(len(self.filtered) > self.PAGE_SIZE)
        self.prev.setEnabled(page > 0)
        self.next.setEnabled(start + len(self.shown) < len(self.filtered))
        self.table.fill([(c["name"], c["nif"], c["code"], c["phone"], f"{c['payment_days']} días",
                          "Activo" if c["active"] else "Inactivo") for c in self.shown], [c["id"] for c in self.shown])
        self.empty.setText("No hay coincidencias. Cambia la búsqueda o el filtro." if self.contacts else
                           "Aquí aparecerán tus clientes. Crea una ficha o importa el listado del programa anterior.")
        if self.shown:
            self.table.selectRow(selected)
        self.selection_changed()

    def selected(self):
        cid = self.table.selected_id()
        return next((contact for contact in self.shown if contact["id"] == cid), None)

    def selection_changed(self):
        contact = self.selected()
        for control in (self.edit_button, self.history_button, self.invoices_button):
            control.setEnabled(bool(contact))
        self.new_budget.setEnabled(bool(contact and contact["active"]))
        self.detail.setText("   ·   ".join(filter(None, (contact["name"], contact["email"], contact["payment_method"],
                                                           f"{contact['payment_days']} días"))) if contact else "")

    def make_budget(self):
        if contact := self.selected():
            self.window.budget_for(contact)

    def show_history(self):
        if contact := self.selected():
            self.window.history_contact = contact
            self.window.history_search.clear()
            self.window.show_page("history")

    def show_invoices(self):
        if contact := self.selected():
            self.window.show_page("invoices")
            self.window.invoices_page.for_contact(contact)

    def new_contact(self):
        self.open_dialog(None)

    def edit_contact(self, *_):
        if contact := self.selected():
            self.open_dialog(contact)

    def open_dialog(self, contact):
        dialog = ContactDialog(self.business, self.window, contact)
        if dialog.exec():
            result = dialog.result_contact
            self.window.customer.refresh()
            self.search.clear()
            self.active_filter.setCurrentIndex(0)
            self.refresh(result["id"])
            self.notice.setText(f"Ficha guardada · {result['name']}")
            self.notice.show()
        dialog.deleteLater()

    def import_ebp_folder(self):
        path = QFileDialog.getExistingDirectory(self, "EBP · Carpeta con Clientes y, si los tienes, Contactos y Direcciones")
        if path:
            self.import_contacts(path=path)

    def import_contacts(self, _checked=False, *, path=None):
        from .client_import_ui import ClientImportDialog
        path = path or ClientImportDialog.select_file(self)
        if not path:
            return
        dialog = ClientImportDialog(self.window, path)
        dialog.exec()
        if dialog.backup:
            self.window.customer.refresh()
            self.search.clear()
            self.active_filter.setCurrentIndex(0)
            self.refresh()
            self.notice.setText(f"Clientes importados: {dialog.number}. Se guardó una copia de seguridad antes de empezar.")
            self.notice.show()
        dialog.deleteLater()


class PaymentsDialog(QDialog):
    """Un único guardado por movimiento, con historial y corrección explícitos."""
    def __init__(self, store, parent=None, *, invoice=None, expense=None):
        super().__init__(parent)
        self.business, self.invoice, self.expense = store.business, invoice, expense
        self.expense_id = expense["id"] if expense else None
        self.receipt_id = None
        self.noun = "pago" if expense else "cobro"
        self.setWindowTitle("Registrar " + self.noun)
        self.resize(700, 560)
        style_dialog(self, parent)
        outer = column(self, 28, 14)
        body = QWidget()
        layout = column(body)
        layout.setContentsMargins(2, 0, 12, 2)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self.identity = expense["description"] if expense else f"{invoice['number']} · {invoice['customer']['name']}"
        layout.addLayout(page_header(label("Registrar " + self.noun, "pageTitle"), label(self.identity, "subtitle", wrap=True)))
        self.summary = label("", "profitValue", wrap=True)
        layout.addWidget(self.summary)
        self.form_widget = QWidget()
        form = QFormLayout(self.form_widget)
        form.setContentsMargins(0, 4, 0, 4)
        self.amount = QLineEdit()
        self.amount.setAccessibleName("Importe recibido en euros" if invoice else "Importe pagado en euros")
        self.paid_on = date_control(actual=True)
        self.paid_on.setMinimumWidth(160)
        self.note = QLineEdit()
        self.note.setAccessibleName("Nota opcional")
        form.addRow("Importe recibido (€)" if invoice else "Importe pagado (€)", self.amount)
        form.addRow("Fecha del " + self.noun, self.paid_on)
        form.addRow("Nota (opcional)", self.note)
        tidy_form(form)
        layout.addWidget(self.form_widget)
        layout.addWidget(label("Se propone el saldo completo. Cámbialo si has recibido solo una parte." if invoice else
                               "Se propone el saldo completo. Puedes registrar un pago parcial.", "muted", wrap=True))
        self.message = label("", "success", wrap=True)
        layout.addWidget(self.message)
        bottom = row()
        self.save_button = button("Guardar " + self.noun, self.save_entry, role="primary", symbol="device-floppy")
        self.new_button = button("Registrar otro " + self.noun, self.new_entry, symbol="plus")
        self.close_button = button("Terminar", self.accept)
        bottom.addStretch()
        bottom.addWidget(self.close_button)
        bottom.addWidget(self.new_button)
        bottom.addWidget(self.save_button)
        outer.addLayout(bottom)
        self.history_button = button("Ver historial", self.toggle_history, role="small", symbol="notes")
        self.history_button.setCheckable(True)
        layout.addWidget(self.history_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.history = QWidget()
        history = column(self.history)
        self.table = DataTable([("Fecha", 110), ("Importe", 115), ("Tipo", 100), ("Nota", 220)], stretch=3)
        self.table.setAccessibleName("Historial de " + self.noun + "s")
        self.table.doubleClicked.connect(self.edit_entry)
        history.addWidget(self.table, 1)
        actions = row()
        self.edit_button = button("Corregir seleccionado", self.edit_entry, symbol="pencil", role="small")
        self.remove_button = button("Retirar seleccionado", self.remove_entry, symbol="trash", role="small")
        actions.addWidget(self.edit_button)
        actions.addWidget(self.remove_button)
        actions.addStretch()
        history.addLayout(actions)
        layout.addWidget(self.history, 1)
        layout.addStretch()
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.refresh()

    def toggle_history(self):
        self.history.setVisible(self.history_button.isChecked())

    def refresh(self):
        if self.expense_id:
            self.expense = next(r for r in self.business.expenses() if r["id"] == self.expense_id)
            self.entries = self.expense["payments"]
            self.outstanding = euros(self.expense["gross"] - self.expense["paid"])
        else:
            self.entries = self.business.receipts(self.invoice["_document_id"])
            self.outstanding = self.business.payment_state(self.invoice)["outstanding"]
        self.summary.setText(f"Pendiente hoy: {format_money(self.outstanding)}")
        set_tone(self.summary, "bad" if self.outstanding > 0 else "ok")
        self.table.fill([(display_date(r["paid_on"]) if r["paid_on"] else "Sin fecha", format_money(euros(r["amount"])),
                          "Anticipo" if r.get("kind") == "advance" else self.noun.capitalize(), r["note"]) for r in self.entries],
                        [r["id"] for r in self.entries], numeric=(1,))
        self.history_button.setText(f"Historial de {self.noun}s ({len(self.entries)})")
        self.history_button.setChecked(bool(self.entries))
        self.toggle_history()
        self.new_entry()
        self.selection_changed()

    def selection_changed(self):
        entry = next((r for r in self.entries if r["id"] == self.table.selected_id()), None)
        self.edit_button.setEnabled(bool(entry))
        self.remove_button.setEnabled(bool(entry) and entry.get("kind") != "advance")
        self.remove_button.setToolTip("Los anticipos se modifican en la factura para conservar su PDF.")

    def new_entry(self):
        self.receipt_id = None
        self.form_widget.setEnabled(self.outstanding > 0)
        self.amount.setReadOnly(False)
        self.amount.setText(format(self.outstanding, ".2f").replace(".", ","))
        self.paid_on.setDate(QDate.currentDate())
        self.note.clear()
        self.message.clear()
        self.save_button.setText("Guardar " + self.noun)
        self.save_button.setEnabled(self.outstanding > 0)
        self.new_button.setVisible(False)

    def edit_entry(self, *_):
        entry = next((r for r in self.entries if r["id"] == self.table.selected_id()), None)
        if entry:
            self.receipt_id = entry["id"]
            self.form_widget.setEnabled(True)
            self.amount.setText(format(euros(entry["amount"]), ".2f").replace(".", ","))
            self.amount.setReadOnly(entry.get("kind") == "advance")
            self.paid_on.setDate(QDate.fromString(entry["paid_on"] or date.today().isoformat(), "yyyy-MM-dd"))
            self.note.setText(entry["note"])
            self.save_button.setText("Guardar corrección")
            self.save_button.setEnabled(True)
            self.new_button.setVisible(self.outstanding > 0)
            self.message.clear()

    def save_entry(self):
        if not self.save_button.isEnabled():
            return
        try:
            amount = parse_decimal(self.amount.text())
            paid_on, note = self.paid_on.date(), self.note.text()
            if self.expense_id:
                self.business.pay_expense(self.expense_id, self.amount.text(), date_text(self.paid_on), self.note.text(), self.receipt_id)
            else:
                self.business.save_receipt(self.invoice["_document_id"], self.amount.text(), date_text(self.paid_on), self.note.text(), self.receipt_id)
            self.refresh()
            self.amount.setText(format(amount, ".2f").replace(".", ","))
            self.paid_on.setDate(paid_on)
            self.note.setText(note)
            self.form_widget.setEnabled(False)
            self.save_button.setEnabled(False)
            self.new_button.setVisible(self.outstanding > 0)
            notice(self.message, f"{self.noun.capitalize()} de {format_money(amount)} guardado. " +
                   (f"Quedan {format_money(self.outstanding)} pendientes." if self.outstanding else "Todo el importe está registrado."))
            self.close_button.setFocus()
        except ERRORS as exc:
            notice(self.message, str(exc), error=True)

    def remove_entry(self):
        entry = next((r for r in self.entries if r["id"] == self.table.selected_id()), None)
        if not entry or entry.get("kind") == "advance":
            return
        text = (f"{self.identity}\n\nRetirar {format_money(euros(entry['amount']))} del "
                f"{display_date(entry['paid_on'])}. Este importe volverá a quedar pendiente.")
        if not confirm_removal(self, text):
            return
        try:
            if self.expense_id:
                self.business.remove_expense_payment(entry["id"])
            else:
                self.business.remove_receipt(entry["id"])
            self.refresh()
            notice(self.message, f"Movimiento retirado. Pendiente: {format_money(self.outstanding)}.")
        except ERRORS as exc:
            notice(self.message, str(exc), error=True)


class VersionsDialog(QDialog):
    def __init__(self, store, invoice, parent=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Versiones de " + invoice["number"])
        self.resize(640, 400)
        style_dialog(self, parent)
        layout = column(self, 28, 14)
        layout.addLayout(page_header(label("Versiones de factura", "pageTitle"), label(
            "Solo la versión vigente cuenta en el resumen. Los PDF anteriores se conservan.", "muted", wrap=True)))
        self.versions = store.versions(invoice)
        self.table = DataTable([("Versión", 75), ("Guardada", 185), ("Total con IVA", 150), ("Estado", 110)], stretch=1, status=3)
        self.table.fill([(r["_revision"], r["created_at"][:19].replace("T", " "), format_money(invoice_totals(r)["gross"]),
                          "Vigente" if r["_revision"] == invoice["_revision"] else "Anterior") for r in self.versions],
                        [r["_revision"] for r in self.versions], numeric=(2,))
        self.table.doubleClicked.connect(self.open_pdf)
        layout.addWidget(self.table, 1)
        actions = row()
        actions.addWidget(button("Ver PDF de la versión", self.open_pdf, symbol="eye", role="primary"))
        actions.addStretch()
        actions.addWidget(button("Cerrar", self.accept))
        layout.addLayout(actions)
        self.table.selectRow(len(self.versions)-1)

    def open_pdf(self, *_):
        invoice = next((r for r in self.versions if r["_revision"] == self.table.selected_id()), None)
        if invoice:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.pdf_path(invoice).resolve())))


class InvoiceDetailsDialog(QDialog):
    """Consulta sin edición, con saldo al corte y movimientos posteriores visibles."""
    def __init__(self, store, invoice, parent=None, *, as_of=None):
        super().__init__(parent)
        self.setWindowTitle("Consultar factura")
        self.resize(730, 510)
        style_dialog(self, parent)
        layout = column(self, 28, 16)
        layout.addLayout(page_header(label(invoice["number"], "pageTitle"), label(
            f"{invoice['customer']['name']}  ·  Emitida el {display_date(invoice['date'])}  ·  "
            f"Vence el {display_date(invoice['due_date'])}", "subtitle", wrap=True)))
        state = store.business.payment_state(invoice, as_of=as_of)
        total = invoice_totals(invoice)["gross"]
        cutoff = display_date((as_of or date.today()).isoformat())
        if as_of and invoice["date"] > as_of.isoformat():
            layout.addWidget(label("Factura emitida después del periodo consultado. Se muestra por un cobro anterior a su emisión.", "field", wrap=True))
        figures = Stats()
        figures.set_values([("Total con IVA", format_money(total)), (f"Cobrado al {cutoff}", format_money(state["collected"]), "ok"),
                            (f"Pendiente al {cutoff}", format_money(state["outstanding"]), "bad" if state["outstanding"] else "")])
        layout.addWidget(figures)
        today = store.business.payment_state(invoice)
        layout.addWidget(label(f"Hoy: {STATES[today['status']]} · Pendiente: {format_money(today['outstanding'])}", "field", wrap=True))
        self.receipts = DataTable([("Fecha", 115), ("Cobro con IVA", 140), ("Nota / periodo", 360)], stretch=2)
        self.receipts.set_empty("notes", "Sin cobros registrados. Usa Registrar cobro cuando recibas un importe.").setVisible(False)
        entries = store.business.receipts(invoice["_document_id"])
        self.receipts.fill([(display_date(r["paid_on"]) if r["paid_on"] else "Sin fecha", format_money(euros(r["amount"])),
                            ("Posterior al periodo consultado. " if as_of and r["paid_on"] and r["paid_on"] > as_of.isoformat() else "") + r["note"])
                           for r in entries], [r["id"] for r in entries], numeric=(1,))
        layout.addWidget(self.receipts, 1)
        layout.addWidget(label("Los cobros sin fecha se descuentan del pendiente; necesitan fecha para figurar en un mes.", "muted", wrap=True))
        actions = row()
        actions.addWidget(button("Abrir PDF", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(store.pdf_path(invoice).resolve()))), symbol="eye"))
        actions.addStretch()
        actions.addWidget(button("Cerrar", self.accept))
        layout.addLayout(actions)


class InvoicesPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window, self.store = window, window.invoice_store
        self.records = []
        self.as_of, self.document_ids, self.contact_filter = None, None, None
        layout = column(self, 18, 16)
        self.hint = label("Encuentra una factura y registra lo que has cobrado.", "subtitle")
        layout.addLayout(page_header(label("Facturas y cobros", "pageTitle"), self.hint, (
            button("Borradores", self.drafts, symbol="file-description"),
            button("Actualizar", self.refresh, symbol="refresh"))))
        self.context_panel = QWidget()
        context = row(self.context_panel)
        self.context_label = label("", "costStrong", wrap=True)
        context.addWidget(self.context_label, 1)
        self.context_back = button("Volver al resumen", self.back_to_context, role="small")
        self.context_clear = button("Ver situación actual", self.reset_filters, role="small")
        context.addWidget(self.context_back)
        context.addWidget(self.context_clear)
        layout.addWidget(self.context_panel)
        self.context_panel.hide()
        panel = card()
        content = self.content = column(panel, 20, 14)
        self.summary = Stats()
        content.addWidget(self.summary)
        self.quick_filters = {}
        for caption, status in (("Por cobrar", "Por cobrar"), ("Vencidas", "Vencida"), ("Cobradas", "Pagada"), ("Todas", "Todos los estados")):
            control = button(caption, lambda _=False, value=status: self.set_status(value), role="segment")
            control.setCheckable(True)
            self.quick_filters[status] = control
        filters = row(spacing=10)
        filters.addWidget(segments(self.quick_filters.values()))
        self.search = QLineEdit()
        self.search.setProperty("role", "search")
        self.search.addAction(icon("search", "muted", 16), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Cliente, número o NIF…")
        self.search.setAccessibleName("Buscar factura")
        filters.addWidget(self.search, 1)
        self.filter_button = button("Más filtros", self.toggle_filters)
        self.filter_button.setCheckable(True)
        filters.addWidget(self.filter_button)
        content.addLayout(filters)
        self.filter_panel = QWidget()
        extra = row(self.filter_panel)
        self.customer, self.period, self.status = Select(), Select(), Select()
        self.customer.setAccessibleName("Cliente")
        self.period.setAccessibleName("Mes de emisión de la factura")
        self.status.setAccessibleName("Estado del cobro")
        for caption, value in (("Por cobrar", "Por cobrar"), ("Cobradas", "Pagada"), ("Todas", "Todos los estados"),
                               ("Vencidas", "Vencida"), ("Cobro parcial", "Parcial"), ("Sin ningún cobro", "Pendiente")):
            self.status.addItem(caption, value)
        for caption, control in (("Cliente", self.customer), ("Emitida en", self.period), ("Estado", self.status)):
            extra.addWidget(label(caption, "field"))
            extra.addWidget(control, 1)
        content.addWidget(self.filter_panel)
        self.filter_panel.hide()
        self.filter_state = QWidget()
        state = row(self.filter_state)
        self.active_filters = label("", "field", wrap=True)
        state.addWidget(self.active_filters, 1)
        state.addWidget(button("Limpiar filtros", self.reset_filters, symbol="x", role="link"))
        content.addWidget(self.filter_state)
        self.table = DataTable([("Cliente", 245), ("Factura", 152), ("Vencimiento", 110), ("Pendiente con IVA", 148), ("Estado", 134)], stretch=0, status=4, strong=0)
        self.table.setAccessibleName("Facturas ordenadas por vencimiento")
        self.table.doubleClicked.connect(self.view_invoice)
        content.addWidget(self.table, 1)
        self.empty = self.table.set_empty("notes")
        actions = row()
        self.pay_button = button("Registrar cobro", self.payments, symbol="plus", role="primary")
        self.view_button = button("Ver factura", self.view_invoice, symbol="eye")
        self.more_button = button("Más opciones", symbol="dots")
        self.more_menu = QMenu(self.more_button)
        for caption, handler in (("Corregir factura…", self.edit_invoice), ("Ver versiones anteriores…", self.versions),
                                 ("Duplicar con número nuevo…", self.duplicate), ("Abrir carpeta", self.open_folder)):
            self.more_menu.addAction(caption, handler)
        self.more_button.setMenu(self.more_menu)
        self.actions = [self.pay_button, self.view_button, self.more_button]
        for control in self.actions:
            actions.addWidget(control)
        actions.addStretch()
        content.addLayout(actions)
        layout.addWidget(panel, 1)
        self.message = label("", "expenseText", wrap=True)
        self.message.hide()
        layout.addWidget(self.message)
        self.table.itemSelectionChanged.connect(self.selection_changed)
        self.search.textChanged.connect(self.filter_rows)
        for control in (self.customer, self.status, self.period):
            control.currentIndexChanged.connect(self.filter_rows)
        self._rows = []
        self._cutoff = None

    def set_status(self, value):
        self.status.setCurrentIndex(self.status.findData(value))

    def toggle_filters(self):
        self.filter_panel.setVisible(self.filter_button.isChecked())

    def reset_filters(self):
        self.as_of, self.document_ids, self.contact_filter = None, None, None
        self.context_back.setText("Volver al resumen")
        self.context_clear.setText("Ver situación actual")
        self.customer.setEnabled(True)
        self.context_panel.hide()
        for control in (self.search, self.customer, self.period, self.status):
            control.blockSignals(True)
        self.search.clear()
        self.customer.setCurrentIndex(0)
        self.period.setCurrentIndex(0)
        self.status.setCurrentIndex(0)
        for control in (self.search, self.customer, self.period, self.status):
            control.blockSignals(False)
        self.filter_rows()

    def for_contact(self, contact):
        self.reset_filters()
        self.contact_filter = contact
        self.context_back.setText("Volver a Clientes")
        self.context_clear.setText("Ver todos los clientes")
        self.context_label.setText(contact["name"])
        self.context_panel.show()
        self.customer.setEnabled(False)
        self.set_status("Todos los estados")
        self.filter_rows()

    def back_to_context(self):
        target = "contacts" if self.contact_filter else "dashboard"
        self.reset_filters()
        self.window.show_page(target)

    def matches_contact(self, invoice):
        contact = self.contact_filter
        if not contact:
            return True
        if invoice.get("contact_id"):
            return invoice["contact_id"] == contact["id"]
        return bool(contact["nif"]) and nif_key(invoice["customer"]["nif"]) == nif_key(contact["nif"])

    def show_context(self, as_of, document_ids, caption):
        self.reset_filters()
        self.as_of, self.document_ids = as_of, set(document_ids)
        self.context_label.setText(f"{caption} · al {display_date(as_of.isoformat())}")
        self.context_panel.show()
        self.set_status("Todos los estados")
        self.refresh()

    def refresh(self, *_):
        try:
            self.records, errors = self.store.list_records()
            self._cutoff = self.as_of
            self._rows = invoice_rows(self.records, self.store.business, as_of=self.as_of)
            for control in (self.customer, self.period):
                control.blockSignals(True)
            selected, period = self.customer.currentData(), self.period.currentData()
            self.customer.clear()
            self.customer.addItem("Todos los clientes", None)
            names = {customer_key(r): r["customer"]["name"] for r in self.records}
            for key, name in sorted(names.items(), key=lambda item: item[1].casefold()):
                self.customer.addItem(name, key)
            self.period.clear()
            self.period.addItem("Todos los meses", None)
            for value in sorted({r["date"][:7] for r in self.records}, reverse=True):
                self.period.addItem(month_caption(value), value)
            self.customer.setCurrentIndex(max(0, self.customer.findData(selected)))
            self.period.setCurrentIndex(max(0, self.period.findData(period)))
            for control in (self.customer, self.period):
                control.blockSignals(False)
            warning = f"No se han podido leer {len(errors)} facturas. Sus importes quedan fuera del total. " if errors else ""
            self.show_message(warning + " ".join(self.store.archive_warnings[:2]))
            self.filter_rows()
        except ERRORS as exc:
            self.show_message(str(exc))

    def show_message(self, message):
        self.message.setText(message)
        self.message.setVisible(bool(message))

    def filter_rows(self, *_):
        selected = self.table.selected_id()
        query, key, period, status = self.search.text().strip().casefold(), self.customer.currentData(), self.period.currentData(), self.status.currentData()
        if self._cutoff != self.as_of:
            self._rows = invoice_rows(self.records, self.store.business, as_of=self.as_of)
            self._cutoff = self.as_of
        rows = [r for r in self._rows
                if (self.document_ids is not None or not self.as_of or r["invoice"]["date"] <= self.as_of.isoformat())
                and (self.document_ids is None or r["invoice"]["_document_id"] in self.document_ids)
                and self.matches_contact(r["invoice"])]
        self.shown = [r for r in rows
                      if search_key(query) in search_key(f"{r['invoice']['number']} {r['invoice']['customer']['name']} {r['invoice']['customer']['nif']} {r['invoice']['customer']['code']}")
                      and (not key or customer_key(r["invoice"]) == key)
                      and (not period or r["invoice"]["date"].startswith(period))
                      and (status == "Todos los estados" or (status == "Por cobrar" and r["outstanding"] > 0) or r["status"] == status)]
        self.shown.sort(key=lambda r: (r["outstanding"] <= 0, r["invoice"]["due_date"], r["invoice"]["number"]))
        self.table.fill([(r["invoice"]["customer"]["name"], r["invoice"]["number"], display_date(r["invoice"]["due_date"]),
                          format_money(r["outstanding"]), STATES[r["status"]]) for r in self.shown],
                        [r["invoice"]["_document_id"] for r in self.shown], numeric=(3,))
        for index, item in enumerate(self.shown):
            self.table.item(index, 3).setForeground(color("bad" if item["outstanding"] else "ok"))
        total = lambda field: sum((r[field] for r in self.shown), Decimal(0))
        invoices = "1 factura" if len(self.shown) == 1 else f"{len(self.shown)} facturas"
        self.summary.setVisible(bool(self.shown))
        self.filter_state.setVisible(bool(self.contact_filter or query or key or period or status not in self.quick_filters))
        self.summary.set_values([
            ("Pendiente", format_money(total("outstanding")), "bad" if total("outstanding") else "ok"),
            ("Cobrado", format_money(total("collected")), "ok"), ("Total con IVA", format_money(total("gross"))),
            ("En la lista", invoices)])
        self.active_filters.setText(" · ".join([self.status.currentText(), self.contact_filter["name"] if self.contact_filter else self.customer.currentText(),
                                                "Emisión: " + self.period.currentText()] + ([f'Búsqueda: {self.search.text()}'] if query else [])))
        for value, control in self.quick_filters.items():
            control.setChecked(status == value)
        count = sum(r["overdue"] for r in rows)
        self.quick_filters["Vencida"].setText(f"Vencidas ({count})")
        self.empty.setVisible(not self.shown)
        self.empty.setText("No hay facturas con estos filtros. Prueba con otra búsqueda o con otro estado." if self.records else
                           "Todavía no hay facturas. Guarda un presupuesto y pulsa Facturar.")
        if self.contact_filter and not self.shown:
            self.empty.setText("No hay facturas de este cliente con los filtros elegidos.")
        if self.shown:
            index = next((i for i, r in enumerate(self.shown) if r["invoice"]["_document_id"] == selected), 0)
            self.table.selectRow(index)
        self.selection_changed()

    def selection_changed(self):
        invoice = self.selected()
        for action in self.actions:
            action.setEnabled(bool(invoice))
        if invoice:
            outstanding = self.store.business.payment_state(invoice)["outstanding"]
            self.pay_button.setText("Registrar cobro" if outstanding else "Ver / corregir cobros")
            self.pay_button.setToolTip("Los nuevos cobros se registran en la situación actual de la factura.")

    def selected(self):
        return next((r for r in self.records if r["_document_id"] == self.table.selected_id()), None)

    def view_invoice(self, *_):
        invoice = self.selected()
        if invoice:
            InvoiceDetailsDialog(self.store, invoice, self.window, as_of=self.as_of).exec()

    def open_pdf(self):
        invoice = self.selected()
        if invoice:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.pdf_path(invoice).resolve())))

    def open_folder(self):
        invoice = self.selected()
        if invoice:
            root = self.store.directory / "facturas" / invoice["_document_id"]
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(root.resolve())))

    def run_editor(self, invoice):
        editor = InvoiceDialog(invoice, self.store, self.window)
        editor.exec()
        editor.deleteLater()
        self.refresh()
        self.window.customer.refresh()

    def edit_invoice(self, *_):
        invoice = self.selected()
        if invoice:
            try:
                self.run_editor(self.store.edit_invoice(invoice))
            except ERRORS as exc:
                self.show_message(str(exc))

    def duplicate(self):
        invoice = self.selected()
        if invoice:
            try:
                self.run_editor(self.store.duplicate_invoice(invoice))
            except ERRORS as exc:
                self.show_message(str(exc))

    def payments(self):
        invoice = self.selected()
        if invoice:
            PaymentsDialog(self.store, self.window, invoice=invoice).exec()
            self.refresh()

    def versions(self):
        invoice = self.selected()
        if invoice:
            try:
                VersionsDialog(self.store, invoice, self.window).exec()
            except ERRORS as exc:
                self.show_message(str(exc))

    def focus_customer(self, key, *, as_of=None):
        self.reset_filters()
        self.as_of = as_of
        if as_of:
            self.context_panel.show()
            self.context_label.setText(f"Pendiente al {display_date(as_of.isoformat())}")
        self.refresh()
        self.customer.setCurrentIndex(max(0, self.customer.findData(key)))
        self.set_status("Por cobrar")

    def drafts(self):
        dialog = DraftsDialog(self.store, self.window)
        dialog.exec()
        self.refresh()


class DraftsDialog(QDialog):
    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("Borradores de factura")
        self.resize(760, 450)
        style_dialog(self, parent)
        layout = column(self, 28, 14)
        layout.addWidget(label("Borradores", "pageTitle"))
        self.table = DataTable([("Factura", 160), ("Cliente", 300), ("Edición", 150)], stretch=1, strong=1)
        self.table.set_empty("file-description", "No hay borradores pendientes. Los que guardes desde el editor aparecerán aquí.")
        self.table.doubleClicked.connect(self.open_draft)
        layout.addWidget(self.table, 1)
        actions = row()
        self.actions = (button("Continuar edición", self.open_draft, symbol="pencil", role="primary"),
                        button("Descartar borrador", self.discard, symbol="trash"))
        for action in self.actions:
            actions.addWidget(action)
        actions.addStretch()
        actions.addWidget(button("Cerrar", self.accept))
        layout.addLayout(actions)
        self.message = label("", "muted", wrap=True)
        layout.addWidget(self.message)
        self.refresh()

    def refresh(self):
        self.drafts_list, errors = [], []
        for path in (self.store.directory / "borradores_factura").glob("*.json"):
            try:
                invoice = self.store.load_draft(path.stem)
                if invoice:
                    self.drafts_list.append((path.stem, invoice))
            except ERRORS as exc:
                errors.append(str(exc))
        self.table.fill([(r["number"], r["customer"]["name"], f"Revisión de v{r['_revision']}" if r.get("_revision") else "Nueva factura")
                         for _, r in self.drafts_list], [key for key, _ in self.drafts_list])
        self.message.setText("\n".join(errors) if errors else "" if not self.drafts_list else "Los borradores no se incluyen en facturación ni cobros.")
        for action in self.actions:
            action.setEnabled(bool(self.drafts_list))
        if self.drafts_list:
            self.table.selectRow(0)

    def open_draft(self, *_):
        invoice = next((r for key, r in self.drafts_list if key == self.table.selected_id()), None)
        if invoice:
            editor = InvoiceDialog(invoice, self.store, self.parentWidget())
            editor.exec()
            editor.deleteLater()
            self.refresh()

    def discard(self):
        key = self.table.selected_id()
        if key and QMessageBox.question(self, "Descartar borrador", "Se descartarán solo los cambios del borrador. Las facturas emitidas se conservan.") == QMessageBox.StandardButton.Yes:
            try:
                invoice = next(r for identifier, r in self.drafts_list if identifier == key)
                self.store.discard_draft(key, invoice["_draft_stamp"])
                self.refresh()
            except ERRORS as exc:
                self.message.setText(str(exc))


class ExpenseDialog(QDialog):
    def __init__(self, store, selected, parent=None, expense=None, *, series=False):
        super().__init__(parent)
        self.store, self.expense, self.series = store, expense, series
        self.saved_expense_id = None
        selected = month_start(selected)
        value = expense or {}
        self.setWindowTitle("Cambiar gasto mensual" if series else "Gasto de empresa")
        self.resize(640, 680)
        style_dialog(self, parent)
        layout = column(self, 28, 14)
        layout.addLayout(page_header(label("Gasto de empresa", "pageTitle"), label(
            "Introduce el importe y la fecha. Puedes añadir más detalles si los necesitas.", "muted", wrap=True)))
        form_widget = QWidget()
        form = QFormLayout(form_widget)
        form.setContentsMargins(2, 4, 12, 4)
        self.extra_fields = QWidget()
        extra = QFormLayout(self.extra_fields)
        extra.setContentsMargins(0, 0, 0, 0)
        self.description = QLineEdit(value.get("description", ""))
        self.description.setAccessibleName("Concepto del gasto")
        form.addRow("Concepto *", self.description)
        self.category = Select()
        self.category.addItems(CATEGORIES)
        self.category.setCurrentText(value.get("category", "Empleados"))
        form.addRow("Categoría", self.category)
        self.supplier = QLineEdit(value.get("supplier", ""))
        extra.addRow("Proveedor / referencia", self.supplier)
        self.base = QLineEdit(format(euros(value["base"]), ".2f").replace(".", ",") if expense else "")
        self.base.setAccessibleName("Gasto sin IVA en euros")
        form.addRow("Importe sin IVA (€) *", self.base)
        self.vat = Select()
        self.vat.setEditable(True)
        self.vat.addItems(["0", "4", "10", "21"])
        self.vat.setCurrentText(value.get("vat", "0"))
        form.addRow("IVA (%)", self.vat)
        self.total = label("—", "expenseStrong")
        form.addRow("Total con IVA", self.total)
        self.period = date_control(value.get("period", selected.isoformat()[:7])+"-01")
        self.period.setDisplayFormat("MM/yyyy")
        if series:
            self.period.setDate(QDate(selected.year, selected.month, 1))
        extra.addRow("A partir del mes" if series else "Asignar al mes", self.period)
        default_date = date.today() if selected == month_start(date.today()) else selected
        self.issued = date_control(value.get("issued_on", default_date.isoformat()))
        self.previous_date = self.issued.date()
        form.addRow("Fecha del gasto", self.issued)
        self.due = date_control(value.get("due_on", default_date.isoformat()))
        extra.addRow("Fecha de vencimiento", self.due)
        self.monthly = CheckBox("Repetir automáticamente cada mes")
        self.monthly.setChecked(series)
        self.monthly.setEnabled(expense is None)
        extra.addRow("", self.monthly)
        self.end_enabled = CheckBox("Último mes (opcional)")
        self.end = date_control(selected.isoformat())
        self.end.setDisplayFormat("MM/yyyy")
        self.repeat_fields = QWidget()
        end_row = row(self.repeat_fields)
        end_row.addWidget(self.end_enabled)
        end_row.addWidget(self.end)
        self.end.setEnabled(False)
        self.end_enabled.toggled.connect(self.end.setEnabled)
        extra.addRow(self.repeat_fields)
        self.end_enabled.setEnabled(expense is None)
        self.repeat_fields.setVisible(series)
        self.monthly.toggled.connect(self.repeat_fields.setVisible)
        self.paid = CheckBox("Ya está pagado: registrar el importe completo")
        self.paid_on = date_control(actual=True)
        self.paid.setEnabled(expense is None)
        form.addRow("", self.paid)
        self.paid_fields = QWidget()
        paid_form = QFormLayout(self.paid_fields)
        paid_form.addRow("Fecha real del pago", self.paid_on)
        form.addRow(self.paid_fields)
        self.paid_fields.hide()
        self.paid.toggled.connect(self.paid_fields.setVisible)
        self.extra_button = button("Más detalles y repetición mensual", role="small")
        self.extra_button.setCheckable(True)
        self.extra_button.setChecked(bool(expense) or series)
        self.extra_button.toggled.connect(self.extra_fields.setVisible)
        form.addRow(self.extra_button)
        form.addRow(self.extra_fields)
        self.extra_fields.setVisible(bool(expense) or series)
        extra.addRow(label("Las repeticiones usan el día del vencimiento. Cambiar mensual conserva los meses anteriores.", "muted", wrap=True))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setMinimumHeight(220)
        paid_form.setContentsMargins(0, 0, 0, 0)
        for part in (form, extra, paid_form):
            tidy_form(part)
        scroll.setWidget(form_widget)
        layout.addWidget(scroll, 1)
        if expense:
            layout.addWidget(label("Los pagos se consultan y corrigen desde Registrar / corregir pago.", "muted", wrap=True))
        self.message = label("", "expenseText", wrap=True)
        layout.addWidget(self.message)
        actions = row()
        actions.addStretch()
        actions.addWidget(button("Cancelar", self.reject))
        actions.addWidget(button("Guardar gasto", self.save, role="primary", symbol="device-floppy"))
        layout.addLayout(actions)
        self.base.textChanged.connect(self.update_total)
        self.vat.currentTextChanged.connect(self.update_total)
        self.issued.dateChanged.connect(self.sync_dates)
        self.update_total()

    def sync_dates(self, value):
        if self.expense is None:
            if self.due.date() == self.previous_date:
                self.due.setDate(value)
            if (self.period.date().year(), self.period.date().month()) == (self.previous_date.year(), self.previous_date.month()):
                self.period.setDate(QDate(value.year(), value.month(), 1))
        self.previous_date = value

    def update_total(self, *_):
        try:
            from .calculator import money
            base, vat = parse_decimal(self.base.text()), parse_decimal(self.vat.currentText())
            self.total.setText(format_money(base + money(base*vat/100)))
        except ValueError:
            self.total.setText("—")

    def save(self):
        value = {"description": self.description.text(), "category": self.category.currentText(), "supplier": self.supplier.text(),
                 "base": self.base.text(), "vat": self.vat.currentText(), "period": date_text(self.period),
                 "issued_on": date_text(self.issued), "due_on": date_text(self.due), "due_day": self.due.date().day()}
        try:
            if self.series:
                template = self.store.business.change_monthly_expense(self.expense["template_id"], value, date_text(self.period))
            elif self.monthly.isChecked():
                template = self.store.business.add_monthly_expense(value, date_text(self.period), date_text(self.end) if self.end_enabled.isChecked() else None)
            else:
                template = None
                self.saved_expense_id = self.store.business.save_expense(value, self.expense["id"] if self.expense else None)
            if template:
                self.saved_expense_id = next(r["id"] for r in self.store.business.expenses() if r["template_id"] == template and r["period"] == date_text(self.period)[:7])
            if self.paid.isChecked() and self.saved_expense_id:
                expense = next(r for r in self.store.business.expenses() if r["id"] == self.saved_expense_id)
                remaining = euros(expense["gross"]-expense["paid"])
                if remaining:
                    self.store.business.pay_expense(self.saved_expense_id, remaining, date_text(self.paid_on))
            self.accept()
        except ERRORS as exc:
            if self.saved_expense_id:
                # El gasto ya existe si falla solo su pago: reintentar conserva su identificador.
                self.expense = next(r for r in self.store.business.expenses() if r["id"] == self.saved_expense_id)
                self.series = False
                self.monthly.setChecked(False)
                self.monthly.setEnabled(False)
            self.message.setText(str(exc))


class TrendChart(QWidget):
    """Columnas mensuales de facturación y gastos. Al señalar un mes se leen sus importes."""
    SERIES = (("sales", "Facturado", "blue600"), ("expenses", "Gastos", "badMark"))

    def __init__(self):
        super().__init__()
        self.values, self.current, self.hovered = [], None, None
        self.setMinimumHeight(150)
        self.setMouseTracking(True)
        self.setAccessibleName("Evolución anual. Barras azules: facturado sin IVA. Barras granates: gastos de empresa sin IVA. Los valores también están en la tabla Evolución.")

    def set_values(self, values, current=None):
        self.values, self.current = values, current
        self.update()

    def _area(self):
        return QRectF(58, 10, max(100, self.width()-62), max(60, self.height()-38))

    def _scale(self):
        """Tope y paso redondos, con un máximo de cuatro tramos. Desde 100 € cada marca es un importe entero."""
        maximum = max([100.0] + [float(r[key]) for r in self.values for key, *_ in self.SERIES])
        size = 10 ** (len(str(int(maximum))) - 1)
        step = next(size*n for n in (.25, .5, 1, 2, 2.5, 5) if maximum / (size*n) <= 4)
        ticks = 1
        while step * ticks < maximum:
            ticks += 1
        return step, ticks

    def mouseMoveEvent(self, event):
        area = self._area()
        index = int((event.position().x()-area.left()) // (area.width()/12))
        hovered = index if 0 <= index < len(self.values) and not self.values[index]["future"] else None
        if hovered != self.hovered:
            self.hovered = hovered
            self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hovered = None
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            font, strong = typeface("caption"), typeface("captionStrong")
            painter.setFont(font)
            area = self._area()
            step, ticks = self._scale()
            thousands = step * ticks >= 10000
            for tick in range(ticks+1):
                y = round(area.bottom() - tick/ticks*area.height()) + .5
                painter.setPen(QPen(color("track" if not tick else "line"), 1))
                painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
                amount = step * tick
                caption = f"{amount/1000:g} k€".replace(".", ",") if thousands and tick else f"{amount:,.0f} €".replace(",", ".")
                painter.setPen(color("muted"))
                painter.drawText(QRectF(0, y-9, area.left()-8, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, caption)
            slot = area.width()/12
            bar = min(20, slot*.3)
            for index, value in enumerate(self.values):
                x = area.left()+slot*index
                if index == self.hovered:
                    painter.fillRect(QRectF(x+2, area.top(), slot-4, area.height()), color("blue100"))
                for position, (key, _, tint) in enumerate(self.SERIES):
                    height = float(value[key])/(step*ticks)*area.height()
                    if height <= 0:
                        continue
                    height = max(2, height)
                    left = x+slot/2-bar-1+position*(bar+2)
                    radius = min(4, height, bar/2)
                    # Extremo redondeado y base recta sobre el eje.
                    shape = QPainterPath(QPointF(left, area.bottom()))
                    shape.lineTo(left, area.bottom()-height+radius)
                    shape.quadTo(left, area.bottom()-height, left+radius, area.bottom()-height)
                    shape.lineTo(left+bar-radius, area.bottom()-height)
                    shape.quadTo(left+bar, area.bottom()-height, left+bar, area.bottom()-height+radius)
                    shape.lineTo(left+bar, area.bottom())
                    painter.fillPath(shape, color(tint))
                painter.setFont(strong if value["month"] == self.current else font)
                painter.setPen(color("blue600" if value["month"] == self.current else "border" if value["future"] else "muted"))
                painter.drawText(QRectF(x, area.bottom()+7, slot, 20), Qt.AlignmentFlag.AlignCenter, MONTHS[index][:3])
            if self.hovered is not None:
                self._reading(painter, area, slot, font, strong)

    def _reading(self, painter, area, slot, font, strong):
        value = self.values[self.hovered]
        lines = [(caption, format_money(value[key]), tint) for key, caption, tint in self.SERIES]
        metrics = QFontMetrics(strong)
        width = max(metrics.horizontalAdvance(f"{caption}  {amount}") for caption, amount, _ in lines) + 54
        center = area.left()+slot*(self.hovered+.5)
        left = center+slot/2+4 if center+slot/2+4+width <= area.right() else center-slot/2-4-width
        box = QRectF(left, area.top()+2, width, 74)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color("blue900"))
        painter.drawRoundedRect(box, 9, 9)
        painter.setPen(color("blue200"))
        painter.setFont(font)
        painter.drawText(box.adjusted(12, 7, -12, 0), Qt.AlignmentFlag.AlignTop, MONTHS[self.hovered])
        for index, (caption, amount, tint) in enumerate(lines):
            line = QRectF(box.left()+12, box.top()+28+index*20, width-24, 20)
            painter.setPen(QPen(color("paper", 150), 1))
            painter.setBrush(color(tint))
            painter.drawRoundedRect(QRectF(line.left(), line.center().y()-5, 10, 10), 3, 3)
            painter.setPen(color("paper"))
            painter.setFont(font)
            painter.drawText(line.adjusted(17, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, caption)
            painter.setFont(strong)
            painter.drawText(line, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, amount)


class Swatch(QWidget):
    """Muestra de color de la leyenda. El nombre de la serie va siempre al lado, en tinta."""
    def __init__(self, tint):
        super().__init__()
        self.tint = tint
        self.setFixedSize(12, 12)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color(self.tint))
            painter.drawRoundedRect(QRectF(1, 1, 10, 10), 3, 3)


class DashboardPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window, self.store = window, window.invoice_store
        layout = column(self, 18, 16)
        self.heading = label("Resumen mensual", "pageTitle")
        self.period_label = label("", "subtitle", wrap=True)
        self.period_mode = Select()
        self.period_mode.addItems(["Este mes", "Otro mes", "Acumulado del año"])
        self.period_mode.setAccessibleName("Periodo del resumen y los gastos")
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(date.today().year)
        self.year.setFixedWidth(132)
        self.year.setAccessibleName("Año del resumen")
        self.month = Select()
        self.month.addItems(MONTHS)
        self.month.setCurrentIndex(date.today().month-1)
        self.month.setAccessibleName("Mes del resumen")
        self.refresh_button = button("", self.refresh, symbol="refresh")
        self.refresh_button.setAccessibleName("Actualizar")
        self.refresh_button.setToolTip("Actualizar")
        self.refresh_button.setFixedWidth(44)
        layout.addLayout(page_header(self.heading, self.period_label,
                                     (self.period_mode, self.month, self.year, self.refresh_button)))
        self.tabs = QTabWidget()
        self.tabs.setObjectName("managementTabs")
        self.tabs.tabBar().hide()
        layout.addWidget(self.tabs, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        summary = QWidget()
        content = self.overview = column(summary, 0, 16)
        content.setContentsMargins(0, 0, 0, 4)
        self.scroll.setWidget(summary)
        summary.setAutoFillBackground(False)
        self.scroll.viewport().setAutoFillBackground(False)
        self.tabs.addTab(self.scroll, "Visión del negocio")
        self.metric_grid = QGridLayout()
        self.metric_grid.setSpacing(16)
        self.metrics = {}
        self.metric_tiles = {}
        for key, caption, sub, role, link in (
            ("sales", "Facturado", "Sin IVA", "metricValue", "Ver facturas"),
            ("cash", "Cobros recibidos", "Con IVA", "cashValue", "Ver cobros"),
            ("expense_base", "Gastos de empresa", "Sin IVA", "expenseValue", "Ver gastos"),
            ("outstanding", "Pendiente de cobro", "Con IVA, incluye meses anteriores", "expenseValue", "Ver pendientes"),
        ):
            tile = card()
            tile_layout = column(tile, 0, 4)
            tile_layout.setContentsMargins(18, 14, 8, 8)
            heading_label = label(caption, "field")
            tile_layout.addWidget(heading_label)
            value = label("—", role)
            value.setAccessibleName(caption)
            tile_layout.addWidget(value)
            note = label(sub, "statCaption", wrap=True)
            note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            tile_layout.addWidget(note, 1)
            command = self.open_pending if key == "outstanding" else lambda _=False, k=key: self.show_metric_detail(k)
            action = button(link, command, role="link")
            action.setContentsMargins(0, 0, 0, 0)
            tile_layout.addWidget(action, alignment=Qt.AlignmentFlag.AlignLeft)
            self.metrics[key] = value
            self.metric_tiles[key] = tile
            if key == "outstanding":
                self.debt_heading, self.metrics["overdue"] = heading_label, note
        content.addLayout(self.metric_grid)
        self.middle = QGridLayout()
        self.middle.setSpacing(16)
        self.chart_panel = card()
        chart_layout = column(self.chart_panel, 20, 12)
        chart_header = row()
        chart_header.addWidget(label("Ventas y gastos de empresa", "section"), 1)
        for caption, tint in (("Facturado", "blue600"), ("Gastos", "badMark")):
            chart_header.addWidget(Swatch(tint))
            chart_header.addWidget(label(caption, "statCaption"))
        chart_layout.addLayout(chart_header)
        self.chart = TrendChart()
        chart_layout.addWidget(self.chart, 1)
        chart_layout.addWidget(label("Importes sin IVA. No descuenta la producción ni representa el beneficio.", "statCaption", wrap=True))
        self.result_panel = card("profit")
        result_layout = column(self.result_panel, 20, 6)
        result_layout.addWidget(label("Resultado estimado", "section"))
        self.metrics["result"] = label("", "profitValue")
        self.metrics["result"].setStyleSheet(f"font-size:{TYPE['title'][1]}px;")
        self.metric_tiles["result"] = self.result_panel
        result_layout.addWidget(self.metrics["result"])
        result_layout.addSpacing(4)
        self.result_lines = {}
        for key, caption in (("sales", "Facturado"), ("production", "Producción estimada"), ("expense_base", "Gastos de empresa")):
            result_layout.addWidget(card("divider"))
            line = row()
            line.setContentsMargins(0, 5, 0, 5)
            line.addWidget(label(caption, "muted"), 1)
            self.result_lines[key] = label("", "field")
            line.addWidget(self.result_lines[key])
            result_layout.addLayout(line)
        self.result_warning = label("", "expenseStrong", wrap=True)
        result_layout.addWidget(self.result_warning)
        result_layout.addStretch()
        result_layout.addWidget(label("Sin IVA. Es una estimación, no el beneficio contable.", "statCaption", wrap=True))
        content.addLayout(self.middle, 1)
        for panel in (self.chart_panel, self.result_panel):
            panel.setMaximumHeight(410)
        self.columns = None
        self.arrange()
        self.detail_button = button("Ver detalle y evolución", self.toggle_details, symbol="list")
        self.detail_button.setCheckable(True)
        content.addWidget(self.detail_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.detail_panel = QWidget()
        detail_content = column(self.detail_panel)
        content.addWidget(self.detail_panel)
        details = card()
        detail_layout = column(details, 20, 14)
        detail_layout.addWidget(label("Detalle del periodo y de los pendientes", "section"))
        self.details = QTabWidget()
        self.details.setMinimumHeight(260)
        self.debts = DataTable([("Empresa cliente", 230), ("Facturas", 90), ("Por cobrar +IVA", 146), ("Vencido +IVA", 146)], stretch=0, strong=0)
        self.debts.doubleClicked.connect(self.open_customer)
        self.details.addTab(self.debts, "Por empresa")
        self.aging = DataTable([("Antigüedad del vencimiento", 250), ("Pendiente con IVA", 180)], stretch=0)
        self.details.addTab(self.aging, "Antigüedad")
        self.forecast = DataTable([("Desde la fecha de corte", 250), ("Cobros previstos +IVA", 180)], stretch=0)
        self.details.addTab(self.forecast, "Próximos 120 días")
        self.dues = DataTable([("Factura", 156), ("Empresa", 250), ("Vence", 110), ("Pendiente +IVA", 140)], stretch=1, strong=1)
        self.dues.doubleClicked.connect(self.open_due)
        self.details.addTab(self.dues, "Facturas pendientes")
        self.evolution = DataTable([("Mes", 150), ("Facturado sin IVA", 180), ("Gastos sin IVA", 180)], stretch=0)
        self.details.addTab(self.evolution, "Evolución")
        self.issued = DataTable([("Factura", 156), ("Empresa", 250), ("Fecha", 110), ("Venta sin IVA", 140)], stretch=1, strong=1)
        self.issued.doubleClicked.connect(lambda: self.open_document(self.issued.selected_id()))
        self.details.addTab(self.issued, "Facturado")
        self.cash = DataTable([("Fecha cobro", 116), ("Factura", 156), ("Empresa", 250), ("Cobro con IVA", 140)], stretch=2, strong=2)
        self.cash.doubleClicked.connect(lambda: self.open_document(self.cash.selected_id()))
        self.details.addTab(self.cash, "Cobros")
        for table in (self.debts, self.dues, self.issued, self.cash):
            table.set_empty("notes", "Sin movimientos en este periodo. Elige otro mes o el acumulado del año.")
        detail_layout.addWidget(self.details)
        actions = row()
        self.open_detail_button = button("Abrir factura seleccionada", self.open_detail, symbol="folder", role="small")
        actions.addWidget(self.open_detail_button)
        self.details.currentChanged.connect(self.update_detail_action)
        actions.addStretch()
        detail_layout.addLayout(actions)
        self.explanation = label("", "muted", wrap=True)
        detail_layout.addWidget(self.explanation)
        detail_content.addWidget(details)
        content.addStretch()
        self.detail_panel.hide()
        self._expenses_tab()
        self.tabs.currentChanged.connect(self.show_heading)
        self.message = label("", "expenseText", wrap=True)
        layout.addWidget(self.message)
        self.year.valueChanged.connect(self.refresh)
        self.month.currentIndexChanged.connect(self.refresh)
        self.period_mode.currentIndexChanged.connect(self.change_period_mode)
        self.month.activated.connect(lambda: self.period_mode.setCurrentIndex(1) if self.period_mode.currentIndex() == 0 else None)

    def arrange(self):
        """Cuatro indicadores en fila, o dos por fila y paneles apilados cuando falta ancho."""
        columns = 2 if self.width() < 800 else 4
        if columns == self.columns:
            return
        self.columns = columns
        for index, key in enumerate(("sales", "cash", "expense_base", "outstanding")):
            self.metric_grid.addWidget(self.metric_tiles[key], index // columns, index % columns)
        for index in range(4):
            self.metric_grid.setColumnStretch(index, int(index < columns))
        wide = columns == 4
        self.middle.addWidget(self.chart_panel, 0, 0)
        self.middle.addWidget(self.result_panel, 0 if wide else 1, 1 if wide else 0)
        self.middle.setColumnStretch(0, 8)
        self.middle.setColumnStretch(1, 5 if wide else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for layout in (self.overview, self.metric_grid, self.middle):
            layout.setSpacing(12 if self.height() < 605 else 16)
        self.arrange()

    def show_heading(self, expenses):
        self.heading.setText("Gastos y pagos" if expenses else "Resumen mensual")

    def change_period_mode(self, *_):
        if self.period_mode.currentIndex() == 0:
            self.month.blockSignals(True)
            self.year.blockSignals(True)
            self.month.setCurrentIndex(date.today().month-1)
            self.year.setValue(date.today().year)
            self.month.blockSignals(False)
            self.year.blockSignals(False)
        self.refresh()

    def toggle_details(self):
        self.detail_panel.setVisible(self.detail_button.isChecked())
        self.detail_button.setText("Ocultar detalle" if self.detail_button.isChecked() else "Ver detalle y evolución")
        if self.detail_button.isChecked():
            QTimer.singleShot(0, self.reveal_detail)

    def reveal_detail(self):
        self.scroll.ensureWidgetVisible(self.details)

    def update_detail_action(self, *_):
        current = self.details.currentWidget()
        self.open_detail_button.setVisible(current in (self.debts, self.dues, self.issued, self.cash))
        self.open_detail_button.setText("Ver facturas de este cliente" if current is self.debts else "Abrir factura seleccionada")

    def show_metric_detail(self, key):
        if key == "expense_base":
            self.include_planned.setChecked(False)
            self.tabs.setCurrentIndex(1)
            return
        self.detail_button.setChecked(True)
        self.toggle_details()
        self.details.setCurrentWidget(self.issued if key == "sales" else self.cash)

    def open_pending(self):
        self.window.show_page("invoices")
        self.window.invoices_page.show_context(self.report["cutoff"],
            [r["invoice"]["_document_id"] for r in self.report["dues"]], "Facturas pendientes")

    def selected_month(self):
        return date(self.year.value(), self.month.currentIndex()+1, 1)

    def _expenses_tab(self):
        page = QWidget()
        outer = column(page, 0)
        outer.setContentsMargins(0, 0, 0, 4)
        panel = card()
        outer.addWidget(panel)
        layout = self.content = column(panel, 20, 14)
        heading = row()
        self.expense_summary = Stats()
        heading.addWidget(self.expense_summary, 1)
        heading.addWidget(button("Añadir gasto", self.add_expense, symbol="plus", role="primary"))
        layout.addLayout(heading)
        self.include_planned = CheckBox("Mostrar también gastos previstos del periodo")
        self.include_planned.toggled.connect(self.refresh_expenses)
        layout.addWidget(self.include_planned)
        self.expense_table = DataTable([("Concepto", 220), ("Mes", 95), ("Sin IVA", 110),
                                        ("Pendiente con IVA", 150), ("Estado", 116)], stretch=0, status=4, strong=0)
        self.expense_table.set_empty("calendar", "Sin gastos en este periodo. Pulsa Añadir gasto. Puedes repetirlo cada mes y anotar los pagos cuando se hagan.")
        self.expense_table.setMinimumHeight(142)
        self.expense_table.doubleClicked.connect(self.edit_expense)
        layout.addWidget(self.expense_table, 1)
        actions = row()
        self.expense_actions = []
        self.expense_more = button("Más opciones", symbol="dots")
        expense_menu = QMenu(self.expense_more)
        self.expense_more.setMenu(expense_menu)
        for caption, handler, symbol in (("Ver / editar gasto", self.edit_expense, "pencil"), ("Registrar / corregir pago", self.expense_payments, "notes"),
                                        ("Cambiar mensual", self.change_monthly, "refresh"), ("Detener mensual", self.stop_monthly, "x"),
                                        ("Archivar", self.archive_expense, "trash")):
            if len(self.expense_actions) < 2:
                control = button(caption, handler, symbol=symbol)
                actions.addWidget(control)
            else:
                control = expense_menu.addAction(caption, handler)
            self.expense_actions.append(control)
        actions.addWidget(self.expense_more)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addWidget(label("El pendiente se calcula al cierre del periodo. Registra cada pago con su fecha real.", "muted", wrap=True))
        self.expense_table.itemSelectionChanged.connect(self.expense_selection_changed)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        page.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.tabs.addTab(scroll, "Gastos y pagos")

    def refresh(self, *_):
        try:
            if self.period_mode.currentIndex() == 0 and self.selected_month() != month_start(date.today()):
                self.period_mode.blockSignals(True)
                self.period_mode.setCurrentIndex(1)
                self.period_mode.blockSignals(False)
            self.report = monthly_report(self.store, self.selected_month(), ytd=self.period_mode.currentIndex() == 2)
            for key, widget in self.metrics.items():
                widget.setText(format_money(self.report[key]))
            for key, widget in self.result_lines.items():
                widget.setText(("" if key == "sales" else "− ") + format_money(self.report[key]))
            negative = self.report["result"] < 0
            set_tone(self.metrics["result"], "bad" if negative else "ok")
            set_property(self.metric_tiles["result"], "role", "expense" if negative else "profit")
            report = self.report
            self.debt_heading.setText(f"Pendiente al {display_date(report['cutoff'].isoformat())}")
            self.metrics["overdue"].setText(f"Con IVA · {format_money(report['overdue'])} vencidos" if report["overdue"] else "Con IVA · nada vencido")
            set_tone(self.metrics["overdue"], "bad" if report["overdue"] else "")
            self.period_label.setText(f"Del {display_date(report['start'].isoformat())} al {display_date(report['cutoff'].isoformat())}" if report["start"] <= report["cutoff"] else "Mes futuro · no incluye movimientos realizados todavía")
            missing = len(report["missing_costs"])
            self.result_warning.setText(f"Estimación incompleta: falta el coste de {missing} factura(s)." if missing else "")
            self.result_warning.setVisible(bool(missing))
            self.explanation.setText(f"Producción estimada de los presupuestos: {format_money(report['production'])}. "
                f"Cobertura: {report['issued_count']-missing}/{report['issued_count']} facturas. "
                + (f"Falta el coste de {missing} factura(s); el resultado está incompleto. " if missing else "")
                + f"Gastos pagados +IVA: {format_money(report['paid_expenses'])} · Cobros menos pagos de gastos: {format_money(report['cash_movement'])}. "
                f"Gastos por pagar +IVA: {format_money(report['expense_debt'])}. "
                "El resultado es orientativo: no incluye otros costes, amortizaciones ni impuestos sobre beneficio; el movimiento no es saldo bancario.")
            self.chart.set_values(report["trend"], self.selected_month().month)
            self.debts.fill([(r["name"], r["count"], format_money(r["outstanding"]), format_money(r["overdue"])) for r in report["customers"]],
                            [r["key"] for r in report["customers"]], numeric=(1, 2, 3))
            self.aging.fill([(key, format_money(amount)) for key, amount in report["aging"].items()], list(report["aging"]), numeric=(1,))
            self.forecast.fill([(key, format_money(amount)) for key, amount in report["forecast"].items()], list(report["forecast"]), numeric=(1,))
            self.dues.fill([(r["invoice"]["number"], r["invoice"]["customer"]["name"], display_date(r["invoice"]["due_date"]), format_money(r["outstanding"]))
                            for r in report["dues"]], [r["invoice"]["_document_id"] for r in report["dues"]], numeric=(3,))
            self.evolution.fill([(MONTHS[r["month"]-1], "—" if r["future"] else format_money(r["sales"]), "—" if r["future"] else format_money(r["expenses"]))
                                 for r in report["trend"]], [r["month"] for r in report["trend"]], numeric=(1, 2))
            self.issued.fill([(r["invoice"]["number"], r["invoice"]["customer"]["name"], display_date(r["invoice"]["date"]), format_money(r["base"]))
                              for r in report["issued"]], [r["invoice"]["_document_id"] for r in report["issued"]], numeric=(3,))
            self.cash.fill([(display_date(r["paid_on"]), r["invoice"]["number"], r["invoice"]["customer"]["name"], format_money(euros(r["amount"])))
                            for r in report["receipts"]], [r["document_id"] for r in report["receipts"]], numeric=(3,))
            for table in (self.debts, self.dues, self.issued, self.cash):
                if table.rowCount():
                    table.selectRow(0)
            self.update_detail_action()
            warnings = self.store.archive_warnings[:2]
            if report["errors"]:
                warnings.append(f"{len(report['errors'])} factura(s) no legibles: importes excluidos. Revísalas en Facturas.")
            if report["undated_advances"]:
                warnings.append(f"Anticipos sin fecha: {format_money(report['undated_advances'])}. Asigna su fecha desde Cobros para incluirlos en el mes recibido.")
            self.message.setText(" ".join(warnings))
            self.message.setVisible(bool(warnings))
            self.refresh_expenses()
        except ERRORS as exc:
            self.message.setText(str(exc))
            self.message.show()

    def refresh_expenses(self):
        self.expenses_shown = [dict(r) for r in self.report["incurred_expenses"]]
        if self.include_planned.isChecked():
            start = self.report["start"].isoformat()[:7]
            end = self.selected_month().isoformat()[:7]
            self.expenses_shown = [dict(r) for r in self.report["expenses"] if start <= r["period"] <= end]
        cutoff = self.report["cutoff"].isoformat()
        for expense in self.expenses_shown:
            expense["paid_at_cutoff"] = sum(p["amount"] for p in expense["payments"] if p["paid_on"] <= cutoff)
        self.expense_table.fill([(r["description"], r["period"][5:7]+"/"+r["period"][:4], format_money(euros(r["base"])), format_money(euros(r["gross"]-r["paid_at_cutoff"])),
                                 "Previsto" if r["issued_on"] > cutoff else "Pagado" if r["paid_at_cutoff"] == r["gross"] else "Vencido" if r["due_on"] < cutoff else "Parcial" if r["paid_at_cutoff"] else "Pendiente")
                                for r in self.expenses_shown], [r["id"] for r in self.expenses_shown], numeric=(2, 3))
        for index, expense in enumerate(self.expenses_shown):
            self.expense_table.item(index, 2).setForeground(color("bad"))
            self.expense_table.item(index, 3).setForeground(color("bad" if expense["gross"] > expense["paid_at_cutoff"] else "ok"))
        base = sum(r["base"] for r in self.expenses_shown)
        due = sum(r["gross"]-r["paid_at_cutoff"] for r in self.expenses_shown)
        count = "1 gasto" if len(self.expenses_shown) == 1 else f"{len(self.expenses_shown)} gastos"
        self.expense_summary.set_values([
            ("Gastos sin IVA", format_money(euros(base)), "bad" if base else ""),
            ("Pendiente de pago con IVA", format_money(euros(due)), "bad" if due else ""),
            ("En la lista", count + (" con previsiones" if self.include_planned.isChecked() else ""))])
        if self.expenses_shown:
            self.expense_table.selectRow(0)
        self.expense_selection_changed()

    def selected_expense(self):
        return next((r for r in self.expenses_shown if r["id"] == self.expense_table.selected_id()), None)

    def expense_selection_changed(self):
        expense = self.selected_expense()
        self.expense_more.setEnabled(bool(expense))
        for index, action in enumerate(self.expense_actions):
            action.setEnabled(bool(expense) and (index not in (2, 3) or bool(expense["template_id"])))

    def add_expense(self):
        ExpenseDialog(self.store, self.selected_month(), self.window).exec()
        self.refresh()

    def edit_expense(self, *_):
        expense = self.selected_expense()
        if expense:
            ExpenseDialog(self.store, self.selected_month(), self.window, expense).exec()
            self.refresh()

    def change_monthly(self):
        expense = self.selected_expense()
        if expense and expense["template_id"]:
            ExpenseDialog(self.store, date.fromisoformat(expense["period"]+"-01"), self.window, expense, series=True).exec()
            self.refresh()

    def expense_payments(self):
        expense = self.selected_expense()
        if expense:
            PaymentsDialog(self.store, self.window, expense=expense).exec()
            self.refresh()

    def stop_monthly(self):
        expense = self.selected_expense()
        if expense and expense["template_id"]:
            dialog = QDialog(self.window)
            dialog.setWindowTitle("Detener repetición mensual")
            style_dialog(dialog, self.window)
            content = column(dialog, 28, 14)
            content.addWidget(label(expense["description"], "section", wrap=True))
            content.addWidget(label("Último mes que quieres mantener", "field"))
            last = date_control(expense["period"]+"-01")
            last.setDisplayFormat("MM/yyyy")
            content.addWidget(last)
            content.addWidget(label("Los gastos anteriores y sus pagos se conservan.", "muted", wrap=True))
            actions = row()
            actions.addWidget(button("Cancelar", dialog.reject))
            actions.addWidget(button("Detener después de ese mes", dialog.accept, role="primary"))
            content.addLayout(actions)
            if dialog.exec():
                try:
                    self.store.business.stop_monthly_expense(expense["template_id"], date_text(last)[:7])
                    self.refresh()
                except ERRORS as exc:
                    self.message.setText(str(exc))

    def archive_expense(self):
        expense = self.selected_expense()
        if expense and QMessageBox.question(self.window, "Archivar gasto", "Se ocultará este gasto del resumen. Si es mensual, los siguientes meses permanecen.") == QMessageBox.StandardButton.Yes:
            try:
                self.store.business.archive_expense(expense["id"])
                self.refresh()
            except ERRORS as exc:
                self.message.setText(str(exc))

    def open_customer(self, *_):
        key = self.debts.selected_id()
        if key:
            self.window.show_page("invoices")
            self.window.invoices_page.focus_customer(key, as_of=self.report["cutoff"])

    def open_due(self, *_):
        selected = self.dues.selected_id()
        if selected:
            self.open_document(selected)

    def open_document(self, document_id):
        if not document_id:
            return
        self.window.show_page("invoices")
        page = self.window.invoices_page
        page.show_context(self.report["cutoff"], [document_id], "Factura del detalle")

    def open_detail(self):
        if self.details.currentWidget() is self.debts and self.debts.selected_id():
            self.open_customer()
        elif self.details.currentWidget() is self.dues and self.dues.selected_id():
            self.open_due()
        elif self.details.currentWidget() in (self.issued, self.cash):
            self.open_document(self.details.currentWidget().selected_id())
        else:
            self.open_pending()
