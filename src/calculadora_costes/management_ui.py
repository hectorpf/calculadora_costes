"""Pantallas Qt de clientes, cartera y resumen mensual; reutilizan el diseño corporativo."""

import sqlite3
from datetime import date
from decimal import Decimal

from PySide6.QtCore import QDate, QEvent, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QCompleter, QDateEdit, QDialog, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QScrollArea, QSpinBox,
    QTabWidget, QVBoxLayout, QWidget,
)

from .business import CATEGORIES, euros, month_start, month_end, nif_key, search_key
from .calculator import format_money, parse_decimal
from .finance import customer_key, invoice_rows, monthly_report
from .invoice import display_date, invoice_totals
from .invoice_ui import InvoiceDialog
from .ui_widgets import DataTable, button, card, icon, label

ERRORS = (OSError, ValueError, RuntimeError, sqlite3.Error)
MONTHS = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre")
STATES = {"Pendiente": "Por cobrar", "Parcial": "Cobro parcial", "Pagada": "Cobrada", "Vencida": "Vencida"}


def month_caption(value):
    return f"{MONTHS[int(value[5:7])-1]} de {value[:4]}"


def notice(widget, text, *, error=False):
    widget.setStyleSheet("color:#A43D51;" if error else "color:#096C52;")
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


def row(parent=None, spacing=8):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def date_control(value=None, *, actual=False):
    widget = QDateEdit(QDate.fromString(value or date.today().isoformat(), "yyyy-MM-dd"))
    widget.setCalendarPopup(True)
    widget.setDisplayFormat("dd/MM/yyyy")
    if actual:
        widget.setMaximumDate(QDate.currentDate())
    return widget


def date_text(widget):
    return widget.date().toString("yyyy-MM-dd")


def style_dialog(dialog, parent):
    dialog.setStyleSheet((parent.styleSheet() if parent else "") + "QDialog { background:#F4F7FC; }")
    area = QApplication.primaryScreen().availableGeometry()
    dialog.resize(min(dialog.width(), area.width()-30), min(dialog.height(), area.height()-45))


class SearchCompleter(QCompleter):
    def splitPath(self, path):
        return [search_key(path)]

    def pathFromIndex(self, index):
        return index.data(Qt.ItemDataRole.DisplayRole)


class SearchCombo(QComboBox):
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
        completer.setMaxVisibleItems(8)
        completer.popup().setUniformItemSizes(True)
        self.setCompleter(completer)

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
        self.lineEdit().setClearButtonEnabled(True)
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
        layout = column(self, 18)
        layout.addWidget(label(title, "pageTitle"))
        layout.addWidget(label("Basta el nombre. La ficha quedará en Clientes para el próximo trabajo." if quick else
                               "Para presupuestar basta el nombre. Para facturar, añade el NIF y la dirección.", "muted", wrap=True))
        form_widget = QWidget()
        form_widget.setObjectName("clientForm")
        form_widget.setStyleSheet("QWidget#clientForm {background:white;border-radius:8px;}")
        form = QFormLayout(form_widget)
        form.setVerticalSpacing(9)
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
            presets.addWidget(button(f"{days} días", lambda _=False, n=days: self.days.setValue(n), role="small"))
        form.addRow("", presets)
        self.active = QCheckBox("Cliente activo para presupuestar")
        self.active.setChecked(bool(self.contact.get("active", True)))
        form.addRow("", self.active)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(form_widget)
        if quick:
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            self.more = more = button("Añadir datos de contacto y facturación", role="small", symbol="plus")
            more.setCheckable(True)
            more.setAutoDefault(False)

            def expand(show):
                for position in range(1, form.rowCount()):
                    form.setRowVisible(position, show)
                form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows if show else QFormLayout.RowWrapPolicy.WrapAllRows)
                more.setText("Ocultar datos opcionales" if show else "Añadir datos de contacto y facturación")
                more.setIcon(icon("minus" if show else "plus"))
                area = self.screen().availableGeometry()
                self.resize(min(670 if show else 575, area.width()-30), min(760 if show else 332, area.height()-50))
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
        layout = column(self, 18, 12)
        top = row()
        top.addWidget(label("Clientes", "pageTitle"), 1)
        self.import_button = button("Importar clientes", symbol="file-spreadsheet")
        sources = QMenu(self.import_button)
        sources.addAction("Elegir un archivo…", self.import_contacts)
        sources.addAction("Elegir la carpeta de EBP…", self.import_ebp_folder)
        self.import_button.setMenu(sources)
        top.addWidget(self.import_button)
        top.addWidget(button("Nuevo cliente", self.new_contact, symbol="plus", role="primary"))
        layout.addLayout(top)
        controls = row()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Nombre, NIF, código, contacto, teléfono o correo…")
        self.search.setAccessibleName("Buscar cliente por nombre, NIF, código, teléfono o correo")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.search.returnPressed.connect(self.edit_contact)
        controls.addWidget(self.search, 1)
        self.active_filter = QComboBox()
        self.active_filter.setAccessibleName("Mostrar clientes activos o inactivos")
        self.active_filter.addItems(["Todos", "Activos", "Inactivos"])
        self.active_filter.currentIndexChanged.connect(self.filter)
        controls.addWidget(self.active_filter)
        layout.addLayout(controls)
        self.notice = label("", "success", wrap=True)
        self.notice.hide()
        layout.addWidget(self.notice)
        panel = card()
        content = column(panel, 13, 9)
        bar = row()
        self.count = label("", "field")
        self.prev = button("Anterior", lambda: self.display_page(self.page-1), role="small")
        self.next = button("Siguiente", lambda: self.display_page(self.page+1), role="small")
        bar.addWidget(self.count, 1)
        bar.addWidget(self.prev)
        bar.addWidget(self.next)
        content.addLayout(bar)
        self.table = DataTable([("Cliente", 270), ("CIF/NIF", 130), ("Código", 101), ("Teléfono", 143), ("Plazo", 90), ("Estado", 90)])
        self.table.setAccessibleName("Clientes. Pulsa Intro para abrir la ficha")
        self.table.doubleClicked.connect(self.edit_contact)
        self.empty = label("", "muted", wrap=True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setParent(self.table.viewport())
        self.table.empty_view = self.empty
        content.addWidget(self.table, 1)
        self.detail = label("", "field", wrap=True)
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
                           "Aquí aparecerán tus clientes.\nCrea una ficha o importa el listado del programa anterior.")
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
        outer = column(self, 18)
        body = QWidget()
        body.setObjectName("paymentForm")
        body.setStyleSheet("QWidget#paymentForm { background:#F4F7FC; }")
        layout = column(body)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        layout.addWidget(label("Registrar " + self.noun, "pageTitle"))
        self.identity = expense["description"] if expense else f"{invoice['number']} · {invoice['customer']['name']}"
        layout.addWidget(label(self.identity, "subtitle", wrap=True))
        self.summary = label("", "profitValue", wrap=True)
        layout.addWidget(self.summary)
        self.form_widget = QWidget()
        form = QFormLayout(self.form_widget)
        self.amount = QLineEdit()
        self.amount.setAccessibleName("Importe recibido en euros" if invoice else "Importe pagado en euros")
        self.paid_on = date_control(actual=True)
        self.paid_on.setMinimumWidth(160)
        self.note = QLineEdit()
        self.note.setAccessibleName("Nota opcional")
        form.addRow("Importe recibido (€)" if invoice else "Importe pagado (€)", self.amount)
        form.addRow("Fecha del " + self.noun, self.paid_on)
        form.addRow("Nota (opcional)", self.note)
        layout.addWidget(self.form_widget)
        layout.addWidget(label("Se propone el saldo completo. Cámbialo si has recibido solo una parte." if invoice else
                               "Se propone el saldo completo. Puedes registrar un pago parcial.", "muted", wrap=True))
        self.message = label("", "success", wrap=True)
        layout.addWidget(self.message)
        bottom = row()
        self.save_button = button("Guardar " + self.noun, self.save_entry, role="primary", symbol="device-floppy")
        self.new_button = button("Registrar otro " + self.noun, self.new_entry, symbol="plus")
        self.close_button = button("Terminar", self.accept)
        bottom.addWidget(self.save_button)
        bottom.addWidget(self.new_button)
        bottom.addStretch()
        bottom.addWidget(self.close_button)
        outer.addLayout(bottom)
        self.history_button = button("Ver historial", self.toggle_history, role="small", symbol="notes")
        self.history_button.setCheckable(True)
        layout.addWidget(self.history_button)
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
        self.summary.setStyleSheet("color:#A43D51;" if self.outstanding > 0 else "color:#096C52;")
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
        layout = column(self, 18)
        layout.addWidget(label("Versiones de factura", "pageTitle"))
        layout.addWidget(label("Solo la versión vigente cuenta en el resumen. Los PDF anteriores se conservan.", "muted", wrap=True))
        self.versions = store.versions(invoice)
        self.table = DataTable([("Versión", 75), ("Guardada", 185), ("Total con IVA", 150), ("Estado", 100)], stretch=1)
        self.table.fill([(r["_revision"], r["created_at"][:19].replace("T", " "), format_money(invoice_totals(r)["gross"]),
                          "Vigente" if r["_revision"] == invoice["_revision"] else "Anterior") for r in self.versions],
                        [r["_revision"] for r in self.versions], numeric=(2,))
        self.table.doubleClicked.connect(self.open_pdf)
        layout.addWidget(self.table, 1)
        layout.addWidget(button("Ver PDF de la versión", self.open_pdf, symbol="eye"))
        layout.addWidget(button("Cerrar", self.accept))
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
        layout = column(self, 18)
        layout.addWidget(label(invoice["number"], "pageTitle"))
        layout.addWidget(label(invoice["customer"]["name"], "section", wrap=True))
        layout.addWidget(label(f"Emitida: {display_date(invoice['date'])} · Vence: {display_date(invoice['due_date'])}", "field"))
        state = store.business.payment_state(invoice, as_of=as_of)
        total = invoice_totals(invoice)["gross"]
        cutoff = display_date((as_of or date.today()).isoformat())
        if as_of and invoice["date"] > as_of.isoformat():
            layout.addWidget(label("Factura emitida después del periodo consultado. Se muestra por un cobro anterior a su emisión.", "field", wrap=True))
        layout.addWidget(label(f"Al {cutoff} · Total: {format_money(total)} · Cobrado: {format_money(state['collected'])} · "
                               f"Pendiente: {format_money(state['outstanding'])}", "costStrong", wrap=True))
        today = store.business.payment_state(invoice)
        layout.addWidget(label(f"Hoy: {STATES[today['status']]} · Pendiente: {format_money(today['outstanding'])}", "field", wrap=True))
        self.receipts = DataTable([("Fecha", 115), ("Cobro con IVA", 140), ("Nota / periodo", 360)], stretch=2)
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
        layout = column(self, 16, 8)
        header = row()
        titles = column(spacing=3)
        titles.addWidget(label("Facturas y cobros", "pageTitle"))
        self.hint = label("Encuentra una factura y registra lo que has cobrado.", "subtitle")
        titles.addWidget(self.hint)
        header.addLayout(titles, 1)
        header.addWidget(button("Borradores", self.drafts, symbol="file-description", role="small"))
        header.addWidget(button("Actualizar", self.refresh, symbol="refresh", role="small"))
        layout.addLayout(header)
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
        content = column(panel, 14)
        tabs = row()
        self.quick_filters = {}
        for caption, status in (("Por cobrar", "Por cobrar"), ("Cobradas", "Pagada"), ("Todas", "Todos los estados"), ("Vencidas", "Vencida")):
            control = button(caption, lambda _=False, value=status: self.set_status(value), role="filter")
            control.setCheckable(True)
            self.quick_filters[status] = control
            tabs.addWidget(control)
        tabs.addStretch()
        content.addLayout(tabs)
        filters = row()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar cliente, número o CIF/NIF…")
        self.search.setAccessibleName("Buscar factura")
        filters.addWidget(self.search, 1)
        self.filter_button = button("Más filtros", self.toggle_filters, role="small")
        self.filter_button.setCheckable(True)
        filters.addWidget(self.filter_button)
        filters.addWidget(button("Limpiar filtros", self.reset_filters, role="small"))
        content.addLayout(filters)
        self.filter_panel = QWidget()
        extra = row(self.filter_panel)
        self.customer, self.period, self.status = QComboBox(), QComboBox(), QComboBox()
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
        self.summary = label("", "costStrong", wrap=True)
        content.addWidget(self.summary)
        self.active_filters = label("", "field", wrap=True)
        content.addWidget(self.active_filters)
        self.table = DataTable([("Cliente", 245), ("Factura", 152), ("Vencimiento", 110), ("Pendiente con IVA", 142), ("Estado", 116)], stretch=0)
        self.table.setAccessibleName("Facturas ordenadas por vencimiento")
        self.table.doubleClicked.connect(self.view_invoice)
        content.addWidget(self.table, 1)
        self.empty = label("", "muted", wrap=True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setParent(self.table.viewport())
        self.table.empty_view = self.empty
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
            self.table.item(index, 3).setForeground(QColor("#A43D51" if item["outstanding"] else "#087454"))
            self.table.item(index, 4).setForeground(QColor("#087454" if item["status"] == "Pagada" else "#A43D51" if item["overdue"] else "#3155A6"))
        total = lambda field: sum((r[field] for r in self.shown), Decimal(0))
        invoices = "1 factura" if len(self.shown) == 1 else f"{len(self.shown)} facturas"
        self.summary.setVisible(bool(self.shown))
        self.active_filters.setVisible(bool(self.contact_filter or query or key or period or status not in self.quick_filters))
        self.summary.setText(f"{invoices} · Pendiente {format_money(total('outstanding'))} · Total {format_money(total('gross'))} · Cobrado {format_money(total('collected'))} · Con IVA")
        self.active_filters.setText(" · ".join([self.status.currentText(), self.contact_filter["name"] if self.contact_filter else self.customer.currentText(),
                                                "Emisión: " + self.period.currentText()] + ([f'Búsqueda: {self.search.text()}'] if query else [])))
        for value, control in self.quick_filters.items():
            control.setChecked(status == value)
        count = sum(r["overdue"] for r in rows)
        self.quick_filters["Vencida"].setText(f"Vencidas ({count})")
        self.empty.setVisible(not self.shown)
        self.empty.setText("No hay facturas con estos filtros. Pulsa Limpiar filtros para volver a Por cobrar." if self.records else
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
        layout = column(self, 18)
        layout.addWidget(label("Borradores", "pageTitle"))
        self.table = DataTable([("Factura", 160), ("Cliente", 300), ("Edición", 150)], stretch=1)
        self.table.doubleClicked.connect(self.open_draft)
        layout.addWidget(self.table, 1)
        actions = row()
        actions.addWidget(button("Continuar edición", self.open_draft, symbol="pencil", role="primary"))
        actions.addWidget(button("Descartar borrador", self.discard, symbol="trash"))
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
        self.message.setText("\n".join(errors) if errors else "No hay borradores pendientes." if not self.drafts_list else "Los borradores no se incluyen en facturación ni cobros.")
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
        self.resize(580, 590)
        style_dialog(self, parent)
        layout = column(self, 18)
        layout.addWidget(label("Gasto de empresa", "pageTitle"))
        layout.addWidget(label("Introduce el importe y la fecha. Puedes añadir más detalles si los necesitas.", "field", wrap=True))
        form_widget = QWidget()
        form_widget.setObjectName("expenseForm")
        form_widget.setStyleSheet("QWidget#expenseForm { background:#F4F7FC; }")
        form = QFormLayout(form_widget)
        self.extra_fields = QWidget()
        extra = QFormLayout(self.extra_fields)
        self.description = QLineEdit(value.get("description", ""))
        self.description.setAccessibleName("Concepto del gasto")
        form.addRow("Concepto *", self.description)
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.category.setCurrentText(value.get("category", "Empleados"))
        form.addRow("Categoría", self.category)
        self.supplier = QLineEdit(value.get("supplier", ""))
        extra.addRow("Proveedor / referencia", self.supplier)
        self.base = QLineEdit(format(euros(value["base"]), ".2f").replace(".", ",") if expense else "")
        self.base.setAccessibleName("Gasto sin IVA en euros")
        form.addRow("Importe sin IVA (€) *", self.base)
        self.vat = QComboBox()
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
        self.monthly = QCheckBox("Repetir automáticamente cada mes")
        self.monthly.setChecked(series)
        self.monthly.setEnabled(expense is None)
        extra.addRow("", self.monthly)
        self.end_enabled = QCheckBox("Último mes (opcional)")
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
        self.paid = QCheckBox("Ya está pagado: registrar el importe completo")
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
    def __init__(self):
        super().__init__()
        self.values = []
        self.setMinimumHeight(190)
        self.setAccessibleName("Evolución anual. Barras azules: facturado sin IVA; rojas: gastos de empresa sin IVA. Los valores también están en la tabla Evolución.")

    def set_values(self, values):
        self.values = values
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(64, 12, max(100, self.width()-78), max(70, self.height()-42))
        maximum = max([1.0] + [float(r[key]) for r in self.values for key in ("sales", "expenses")]) * 1.15
        for step in range(4):
            y = area.bottom() - step/3*area.height()
            painter.setPen(QPen(QColor("#E5EDF9"), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor("#7386BA"))
            value = maximum * step/3
            caption = f"{value/1000:.1f} k€" if maximum >= 1000 else f"{value:.0f} €"
            painter.drawText(QRectF(0, y-8, 57, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, caption)
        width = area.width()/12
        for index, value in enumerate(self.values):
            x = area.left()+width*index
            for key, offset, color in (("sales", .18, "#377AF2"), ("expenses", .51, "#DD8796")):
                height = float(value[key])/maximum*area.height()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(color))
                painter.drawRoundedRect(QRectF(x+width*offset, area.bottom()-height, width*.25, height), 2, 2)
            painter.setPen(QColor("#ACBAD6" if value["future"] else "#6079AB"))
            painter.drawText(QRectF(x, area.bottom()+8, width, 20), Qt.AlignmentFlag.AlignCenter, MONTHS[index][:3])


class DashboardPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window, self.store = window, window.invoice_store
        layout = column(self, 16, 8)
        heading = row()
        titles = column(spacing=3)
        self.heading = label("Resumen mensual", "pageTitle")
        self.caption = label("Qué ha pasado en el periodo y qué queda pendiente.", "subtitle", wrap=True)
        titles.addWidget(self.heading)
        titles.addWidget(self.caption)
        heading.addLayout(titles, 1)
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(date.today().year)
        self.year.setFixedWidth(120)
        self.year.setAccessibleName("Año del resumen")
        self.month = QComboBox()
        self.month.addItems(MONTHS)
        self.month.setCurrentIndex(date.today().month-1)
        self.month.setAccessibleName("Mes del resumen")
        heading.addWidget(self.month)
        heading.addWidget(self.year)
        layout.addLayout(heading)
        controls = row()
        self.period_mode = QComboBox()
        self.period_mode.addItems(["Este mes", "Otro mes", "Acumulado del año"])
        self.period_mode.setAccessibleName("Periodo del resumen y los gastos")
        controls.addWidget(self.period_mode)
        self.period_label = label("", "field", wrap=True)
        controls.addWidget(self.period_label, 1)
        controls.addWidget(button("Actualizar", self.refresh, symbol="refresh", role="small"))
        layout.addLayout(controls)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("managementTabs")
        self.tabs.tabBar().hide()
        layout.addWidget(self.tabs, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        summary = QWidget()
        summary.setObjectName("dashboardContent")
        content = column(summary, 12, 12)
        self.scroll.setWidget(summary)
        summary.setAutoFillBackground(False)
        self.scroll.viewport().setAutoFillBackground(False)
        self.tabs.addTab(self.scroll, "Visión del negocio")
        self.period_heading = label("En este periodo", "section")
        content.addWidget(self.period_heading)
        metrics = QGridLayout()
        metrics.setSpacing(10)
        self.metrics = {}
        self.metric_tiles = {}
        for index, (key, caption, sub, role) in enumerate((
            ("sales", "Facturado", "Sin IVA · facturas emitidas", "card"),
            ("cash", "Cobros recibidos", "Con IVA · pueden ser de otras facturas", "profit"),
            ("expense_base", "Gastos de empresa", "Sin IVA · gastos de este periodo", "expense"),
        )):
            tile = card(role)
            tile_layout = column(tile, 13, 3)
            tile_layout.addWidget(label(caption, "costStrong"))
            value = label("—", "expenseValue" if role == "expense" else "profitValue" if role == "profit" else "metricValue")
            value.setAccessibleName(caption)
            tile_layout.addWidget(value)
            tile_layout.addWidget(label(sub, "muted", wrap=True))
            link = "Ver facturas" if key == "sales" else "Ver cobros" if key == "cash" else "Ver gastos"
            tile_layout.addWidget(button(link, lambda _=False, k=key: self.show_metric_detail(k), role="small"))
            metrics.addWidget(tile, index//3, index % 3)
            self.metrics[key] = value
            self.metric_tiles[key] = tile
        content.addLayout(metrics)
        balances = row(spacing=10)
        debt = card("expense")
        debt_layout = column(debt, 13, 5)
        self.debt_heading = label("Pendiente a esta fecha", "section", wrap=True)
        debt_layout.addWidget(self.debt_heading)
        self.metrics["outstanding"] = label("", "expenseValue")
        debt_layout.addWidget(self.metrics["outstanding"])
        self.metrics["overdue"] = label("", "expenseStrong", wrap=True)
        debt_layout.addWidget(self.metrics["overdue"])
        debt_layout.addWidget(label("Con IVA · incluye facturas de meses anteriores", "muted", wrap=True))
        debt_layout.addWidget(button("Ver pendientes", self.open_pending, role="small"))
        balances.addWidget(debt, 1)
        result = card("profit")
        result_layout = column(result, 13, 5)
        result_layout.addWidget(label("Resultado estimado", "section"))
        self.metrics["result"] = label("", "profitValue")
        self.metric_tiles["result"] = result
        result_layout.addWidget(self.metrics["result"])
        self.result_formula = label("", "field", wrap=True)
        self.result_warning = label("", "expenseStrong", wrap=True)
        result_layout.addWidget(self.result_formula)
        result_layout.addWidget(self.result_warning)
        result_layout.addWidget(label("Sin IVA · estimación, no beneficio contable definitivo", "muted", wrap=True))
        balances.addWidget(result, 2)
        content.addLayout(balances)
        self.detail_button = button("Ver detalle y evolución", self.toggle_details, symbol="chart-bar")
        self.detail_button.setCheckable(True)
        content.addWidget(self.detail_button)
        self.detail_panel = QWidget()
        detail_content = column(self.detail_panel)
        content.addWidget(self.detail_panel)
        self.explanation = label("", "muted", wrap=True)
        detail_content.addWidget(self.explanation)
        chart_panel = card()
        chart_layout = column(chart_panel, 14, 6)
        chart_header = row()
        chart_header.addWidget(label("Ventas y gastos de empresa", "section"), 1)
        chart_header.addWidget(label("● Facturado sin IVA", "blueText"))
        chart_header.addWidget(label("● Gastos sin IVA", "expenseText"))
        chart_layout.addLayout(chart_header)
        self.chart = TrendChart()
        chart_layout.addWidget(self.chart)
        chart_layout.addWidget(label("Sin IVA. El gráfico no descuenta producción y no representa el beneficio.", "muted", wrap=True))
        details = card()
        detail_layout = column(details, 14)
        detail_layout.addWidget(label("Detalle del periodo y de los pendientes", "section"))
        self.details = QTabWidget()
        self.details.setMinimumHeight(230)
        self.debts = DataTable([("Empresa cliente", 230), ("Facturas", 65), ("Por cobrar +IVA", 140), ("Vencido +IVA", 140)], stretch=0)
        self.debts.doubleClicked.connect(self.open_customer)
        self.details.addTab(self.debts, "Por empresa")
        self.aging = DataTable([("Antigüedad del vencimiento", 250), ("Pendiente con IVA", 180)], stretch=0)
        self.details.addTab(self.aging, "Antigüedad")
        self.forecast = DataTable([("Desde la fecha de corte", 250), ("Cobros previstos +IVA", 180)], stretch=0)
        self.details.addTab(self.forecast, "Próximos 120 días")
        self.dues = DataTable([("Factura", 140), ("Empresa", 250), ("Vence", 100), ("Pendiente +IVA", 130)], stretch=1)
        self.dues.doubleClicked.connect(self.open_due)
        self.details.addTab(self.dues, "Facturas pendientes")
        self.evolution = DataTable([("Mes", 150), ("Facturado sin IVA", 180), ("Gastos sin IVA", 180)], stretch=0)
        self.details.addTab(self.evolution, "Evolución")
        self.issued = DataTable([("Factura", 140), ("Empresa", 250), ("Fecha", 100), ("Venta sin IVA", 130)], stretch=1)
        self.issued.doubleClicked.connect(lambda: self.open_document(self.issued.selected_id()))
        self.details.addTab(self.issued, "Facturado")
        self.cash = DataTable([("Fecha cobro", 100), ("Factura", 140), ("Empresa", 250), ("Cobro con IVA", 130)], stretch=2)
        self.cash.doubleClicked.connect(lambda: self.open_document(self.cash.selected_id()))
        self.details.addTab(self.cash, "Cobros")
        detail_layout.addWidget(self.details)
        actions = row()
        self.open_detail_button = button("Abrir factura seleccionada", self.open_detail, symbol="folder", role="small")
        actions.addWidget(self.open_detail_button)
        self.details.currentChanged.connect(self.update_detail_action)
        actions.addStretch()
        detail_layout.addLayout(actions)
        detail_content.addWidget(details)
        detail_content.addWidget(chart_panel)
        self.detail_panel.hide()
        content.addStretch()
        self._expenses_tab()
        self.tabs.currentChanged.connect(self.show_heading)
        self.message = label("", "expenseText", wrap=True)
        layout.addWidget(self.message)
        self.year.valueChanged.connect(self.refresh)
        self.month.currentIndexChanged.connect(self.refresh)
        self.period_mode.currentIndexChanged.connect(self.change_period_mode)
        self.month.activated.connect(lambda: self.period_mode.setCurrentIndex(1) if self.period_mode.currentIndex() == 0 else None)

    def show_heading(self, expenses):
        self.heading.setText("Gastos y pagos" if expenses else "Resumen mensual")
        self.caption.setText("Registra gastos, vencimientos y pagos del periodo." if expenses
                             else "Qué ha pasado en el periodo y qué queda pendiente.")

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
        page.setObjectName("expenseContent")
        layout = column(page, 14, 8)
        heading = row()
        heading.addWidget(label("Gastos de empresa", "section"), 1)
        heading.addWidget(button("Añadir gasto", self.add_expense, symbol="plus", role="primary"))
        layout.addLayout(heading)
        layout.addWidget(label("Puedes repetir un gasto cada mes y anotar los pagos cuando se hagan.", "muted", wrap=True))
        self.expense_summary = label("", "expenseStrong", wrap=True)
        layout.addWidget(self.expense_summary)
        self.include_planned = QCheckBox("Mostrar también gastos previstos del periodo")
        self.include_planned.toggled.connect(self.refresh_expenses)
        layout.addWidget(self.include_planned)
        self.expense_table = DataTable([("Concepto", 220), ("Mes", 95), ("Sin IVA", 100),
                                        ("Pendiente con IVA", 148), ("Estado", 100)], stretch=0)
        self.expense_table.setMinimumHeight(142)
        self.expense_table.doubleClicked.connect(self.edit_expense)
        layout.addWidget(self.expense_table, 1)
        actions = row()
        self.expense_actions = []
        self.expense_more = button("Más opciones", symbol="dots", role="small")
        expense_menu = QMenu(self.expense_more)
        self.expense_more.setMenu(expense_menu)
        for caption, handler, symbol in (("Ver / editar gasto", self.edit_expense, "pencil"), ("Registrar / corregir pago", self.expense_payments, "chart-bar"),
                                        ("Cambiar mensual", self.change_monthly, "refresh"), ("Detener mensual", self.stop_monthly, "x"),
                                        ("Archivar", self.archive_expense, "trash")):
            if len(self.expense_actions) < 2:
                control = button(caption, handler, symbol=symbol, role="small")
                actions.addWidget(control)
            else:
                control = expense_menu.addAction(caption, handler)
            self.expense_actions.append(control)
        actions.addWidget(self.expense_more)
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
            negative = self.report["result"] < 0
            self.metrics["result"].setStyleSheet("color:#A43D51;" if negative else "color:#096C52;")
            tile = self.metric_tiles["result"]
            tile.setProperty("role", "expense" if negative else "profit")
            tile.style().unpolish(tile)
            tile.style().polish(tile)
            report = self.report
            self.period_heading.setText("De enero al mes seleccionado" if report["ytd"] else month_caption(self.selected_month().isoformat()))
            self.debt_heading.setText(f"Pendiente al {display_date(report['cutoff'].isoformat())}")
            self.metrics["overdue"].setText(f"De este importe, {format_money(report['overdue'])} están vencidos")
            self.result_formula.setText(f"Facturado {format_money(report['sales'])}\n− Producción estimada {format_money(report['production'])}\n− Gastos de empresa {format_money(report['expense_base'])}")
            self.period_label.setText(f"{display_date(report['start'].isoformat())} – {display_date(report['cutoff'].isoformat())}" if report["start"] <= report["cutoff"] else "Mes futuro · no incluye movimientos realizados todavía")
            missing = len(report["missing_costs"])
            self.result_warning.setText(f"Estimación incompleta: falta el coste de {missing} factura(s)." if missing else "")
            self.result_warning.setVisible(bool(missing))
            self.explanation.setText(f"Producción estimada de los presupuestos: {format_money(report['production'])}. "
                f"Cobertura: {report['issued_count']-missing}/{report['issued_count']} facturas. "
                + (f"Falta el coste de {missing} factura(s); el resultado está incompleto. " if missing else "")
                + f"Gastos pagados +IVA: {format_money(report['paid_expenses'])} · Cobros menos pagos de gastos: {format_money(report['cash_movement'])}. "
                f"Gastos por pagar +IVA: {format_money(report['expense_debt'])}. "
                "El resultado es orientativo: no incluye otros costes, amortizaciones ni impuestos sobre beneficio; el movimiento no es saldo bancario.")
            self.chart.set_values(report["trend"])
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
        for index in range(len(self.expenses_shown)):
            for col in (2, 3):
                self.expense_table.item(index, col).setForeground(QColor("#A43D51"))
        base = sum(r["base"] for r in self.expenses_shown)
        due = sum(r["gross"]-r["paid_at_cutoff"] for r in self.expenses_shown)
        count = "1 gasto" if len(self.expenses_shown) == 1 else f"{len(self.expenses_shown)} gastos"
        self.expense_summary.setText(count +
            (" · Incluye previsiones" if self.include_planned.isChecked() else "") +
            f" · Sin IVA {format_money(euros(base))} · Pendiente con IVA {format_money(euros(due))}")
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
            content = column(dialog, 18)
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
