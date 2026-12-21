"""Editor sobre la hoja real y archivo de facturas para la aplicación Qt."""

import copy
import sqlite3
from datetime import date, timedelta

import pymupdf as pdf
from PySide6.QtCore import QDate, QEvent, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QGraphicsRectItem,
    QGraphicsScene, QGraphicsView, QHBoxLayout, QLineEdit, QMessageBox,
    QAbstractItemView, QDateEdit, QFormLayout, QPlainTextEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from .calculator import format_money, parse_decimal
from .invoice import (
    company_config, display_date, invoice_digest, invoice_totals, iso_date,
    normalize_invoice, render_invoice,
)
from .theme import PALETTE, color, stylesheet
from .ui_widgets import CheckBox, DataTable, button, calendar_popup, card, label, segments, tidy_form


def column(parent, margin=0, spacing=10):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return layout


def row(parent=None, spacing=8):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


class FieldArea(QGraphicsRectItem):
    def __init__(self, canvas, field, offset):
        x0, y0, x1, y1 = field.rect
        super().__init__(QRectF(x0, y0+offset, x1-x0, y1-y0))
        self.canvas, self.field, self.offset = canvas, field, offset
        self.hovered = False
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self.setToolTip(f"{field.title} · Pulsa para editar")
        self.setZValue(1)

    def paint(self, painter, option, widget=None):
        if self.canvas.guides or self.hovered:
            painter.setPen(QPen(color("blue600" if self.hovered else "blue300"), .65,
                                Qt.PenStyle.SolidLine if self.hovered else Qt.PenStyle.DotLine))
            painter.setBrush(color("blue600", 16 if self.hovered else 4))
            painter.drawRect(self.rect())
            if not self.field.text.strip():
                painter.setPen(color("blue500"))
                text_font = QFont("Arial")
                text_font.setPixelSize(8)
                painter.setFont(text_font)
                painter.drawText(self.rect().adjusted(2, 0, -2, 0), Qt.AlignmentFlag.AlignTop, self.field.title)

    def hoverEnterEvent(self, event):
        self.hovered = True
        self.update()

    def hoverLeaveEvent(self, event):
        self.hovered = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            QTimer.singleShot(0, lambda: self.canvas.start_edit(self.field, self.offset))
            event.accept()


class InvoiceCanvas(QGraphicsView):
    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.setBackgroundBrush(color("blue100"))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setAccessibleName("Factura editable. Usa la lista de campos para editar también con el teclado.")
        self.guides, self.active, self.areas = True, None, []
        self._committing = False
        self.zoom, self.fit_mode = 1.0, "width"

    def set_document(self, data, fields):
        scroll = self.verticalScrollBar().value()
        self.scene().clear()
        self.areas = []
        with pdf.open(stream=data, filetype="pdf") as document:
            for index, page in enumerate(document):
                offset = index*(page.rect.height+24)
                pix = page.get_pixmap(matrix=pdf.Matrix(1.7, 1.7), alpha=False)
                img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
                item = self.scene().addPixmap(QPixmap.fromImage(img))
                item.setScale(page.rect.width/pix.width)
                item.setPos(0, offset)
                for field in fields[index]:
                    area = FieldArea(self, field, offset)
                    self.scene().addItem(area)
                    self.areas.append(area)
            self.scene().setSceneRect(-15, -15, 625.28, len(document)*865.89+6)
        self.apply_zoom()
        self.verticalScrollBar().setValue(scroll)

    def apply_zoom(self):
        if self.fit_mode == "width":
            # La escena incluye los dos márgenes. Conservarlos evita desplazamiento lateral.
            self.zoom = max(.25, min(2.5, (self.viewport().width()-2)/max(1, self.sceneRect().width())))
        elif self.fit_mode == "page":
            self.zoom = max(.25, min((self.viewport().width()-36)/595.28, (self.viewport().height()-36)/841.89))
        self.resetTransform()
        self.scale(self.zoom, self.zoom)
        self.dialog.zoom_label.setText(f"{self.zoom*100:.0f} %")

    def change_zoom(self, factor):
        self.fit_mode = None
        self.zoom = max(.3, min(3, self.zoom*factor))
        self.apply_zoom()

    def fit(self, mode):
        self.fit_mode = mode
        self.apply_zoom()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_zoom()

    def start_edit(self, field, offset):
        if not self.finish_edit():
            return
        self.dialog.select_field(field)
        editor = QPlainTextEdit() if field.multiline else QLineEdit()
        editor.setAccessibleName(field.title)
        editor.setToolTip("Ctrl+Intro para aplicar · Esc para cancelar" if field.multiline else "Intro para aplicar · Esc para cancelar")
        editor.setStyleSheet(f"background:white; color:black; border:1px solid {PALETTE['blue600']}; border-radius:0; padding:1px; min-height:0; selection-background-color:{PALETTE['blue600']};"
                            f"font-size:{field.size}px; font-weight:{700 if field.bold else 400};")
        text_font = QFont("Microsoft Sans Serif" if field.key[0] == "lines" and field.multiline else "Arial")
        text_font.setPointSizeF(field.size*72/96)
        text_font.setBold(field.bold)
        editor.setFont(text_font)
        if field.multiline:
            editor.setPlainText(field.text)
            editor.document().setDocumentMargin(1)
        else:
            editor.setText(field.text)
            if field.numeric:
                editor.setAlignment(Qt.AlignmentFlag.AlignRight)
        x0, y0, x1, y1 = field.rect
        proxy = self.scene().addWidget(editor)
        proxy.setZValue(3)
        proxy.setPos(x0, y0+offset)
        proxy.resize(max(x1-x0, 80), max(y1-y0, 42 if field.multiline else 18))
        self.active = (field, editor, proxy)
        editor.installEventFilter(self)
        self.ensureVisible(proxy, 40, 40)
        editor.setFocus(Qt.FocusReason.MouseFocusReason)
        if not field.multiline:
            editor.selectAll()

    def eventFilter(self, obj, event):
        if self.active and obj is self.active[1]:
            if event.type() == QEvent.Type.KeyPress:
                if event.key() == Qt.Key.Key_Escape:
                    self.cancel_edit()
                    return True
                if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    if not self.active[0].multiline or event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                        self.finish_edit()
                        return True
            elif event.type() == QEvent.Type.FocusOut and not self._committing:
                QTimer.singleShot(0, lambda: self.finish_edit() if self.active and self.active[1] is obj else None)
        return super().eventFilter(obj, event)

    def cancel_edit(self):
        if self.active:
            _, editor, proxy = self.active
            self.active = None
            editor.removeEventFilter(self)
            self.scene().removeItem(proxy)
            proxy.deleteLater()

    def finish_edit(self):
        if not self.active or self._committing:
            return True
        self._committing = True
        field, editor, _proxy = self.active
        text = editor.toPlainText() if field.multiline else editor.text()
        preview = self.dialog.prepare_edit(field, text)
        if preview is None:
            self._committing = False
            editor.setFocus()
            return False
        self.cancel_edit()
        self.dialog.publish_preview(*preview)
        self._committing = False
        return True

    def edit_key(self, key):
        area = next((area for area in self.areas if area.field.key == key), None)
        if area:
            self.start_edit(area.field, area.offset)


class InvoiceFieldsDialog(QDialog):
    """Edición legible de los datos habituales; la misma validación y vista previa."""
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setWindowTitle("Datos y conceptos de la factura")
        area = QApplication.primaryScreen().availableGeometry()
        self.resize(min(980, area.width()-30), min(730, area.height()-35))
        layout = column(self, 22)
        layout.addWidget(label("Datos y conceptos", "pageTitle"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        fields = column(body)
        fields.setContentsMargins(2, 0, 12, 2)
        form = QFormLayout()
        self.customer_fields = {}
        for key, caption in (("name", "Cliente"), ("nif", "CIF/NIF"), ("address", "Dirección")):
            control = QLineEdit(editor.invoice["customer"][key]) if key != "address" else QPlainTextEdit(editor.invoice["customer"][key])
            if key == "address":
                control.setMaximumHeight(65)
            control.setAccessibleName(caption)
            self.customer_fields[key] = control
            form.addRow(caption, control)
        self.dates = {}
        for key, caption in (("date", "Fecha de factura"), ("due_date", "Vencimiento")):
            control = calendar_popup(QDateEdit(QDate.fromString(editor.invoice[key], "yyyy-MM-dd")))
            control.setAccessibleName(caption)
            self.dates[key] = control
            form.addRow(caption, control)
        tidy_form(form)
        fields.addLayout(form)
        fields.addWidget(label("Conceptos · doble clic o F2 para cambiar una celda", "field"))
        self.table = DataTable([("Código", 100), ("Concepto / nota", 320), ("Cantidad", 100), ("Precio sin IVA", 130), ("IVA %", 84)], stretch=1, strong=1)
        self.table.setMinimumHeight(185)
        self.table.setAccessibleName("Conceptos editables de factura")
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self.table.fill([(r.get("code", ""), r["description"], r.get("quantity", "").replace(".", ","), r.get("unit_price", "").replace(".", ","), r.get("vat", "").replace(".", ","))
                         for r in editor.invoice["lines"]], list(range(len(editor.invoice["lines"]))), numeric=(2, 3, 4))
        for row_index, line in enumerate(editor.invoice["lines"]):
            if line["kind"] == "note":
                for col in (2, 3, 4):
                    item = self.table.item(row_index, col)
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        fields.addWidget(self.table, 1)
        fields.addWidget(label("Para añadir, quitar u ordenar conceptos, utiliza los controles de la vista previa.", "muted", wrap=True))
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        self.message = label("", "expenseText", wrap=True)
        layout.addWidget(self.message)
        actions = row()
        actions.addStretch()
        actions.addWidget(button("Cancelar", self.reject))
        self.apply_button = button("Aplicar y revisar", self.apply, role="primary")
        actions.addWidget(self.apply_button)
        layout.addLayout(actions)

    def apply(self):
        # Finaliza la celda activa antes de leerla, también si se acciona por teclado.
        self.apply_button.setFocus()
        QApplication.processEvents()
        candidate = copy.deepcopy(self.editor.invoice)
        original_customer = dict(candidate["customer"])
        for key, control in self.customer_fields.items():
            candidate["customer"][key] = control.toPlainText() if key == "address" else control.text()
        if candidate["customer"] != original_customer:
            candidate["contact_id"] = None
        for key, control in self.dates.items():
            candidate[key] = control.date().toString("yyyy-MM-dd")
        for row_index, line in enumerate(candidate["lines"]):
            for col, key in enumerate(("code", "description", "quantity", "unit_price", "vat")):
                if line["kind"] == "note" and col > 1:
                    continue
                text = self.table.item(row_index, col).text()
                try:
                    line[key] = str(parse_decimal(text, field_name=self.table.horizontalHeaderItem(col).text())) if col > 1 else text
                except ValueError as exc:
                    self.message.setText(str(exc))
                    return
        try:
            candidate = normalize_invoice(candidate)
            rendered = render_invoice(candidate, self.editor.store.project_root)
            self.editor.publish_preview(candidate, *rendered)
            self.accept()
        except (OSError, ValueError, RuntimeError, ArithmeticError) as exc:
            self.message.setText(str(exc))


class InvoiceDialog(QDialog):
    def __init__(self, invoice, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.invoice = normalize_invoice(invoice)
        self.saved_digest = invoice_digest(self.invoice)
        self.final_path = None
        self.selected_line = None
        self.setWindowTitle("BJC DOVIER · Revisar y editar factura")
        area = QApplication.primaryScreen().availableGeometry()
        self.setMinimumSize(min(930, area.width()-30), min(540, area.height()-35))
        self.resize(min(1160, area.width()-30), min(820, area.height()-35))
        if parent is None:
            self.setStyleSheet(stylesheet())
        layout = column(self, 18, 12)
        heading = row()
        title = QWidget()
        titles = column(title, spacing=1)
        titles.addWidget(label("Revisar factura", "pageTitle"))
        titles.addWidget(label("Revisa el PDF. Usa Datos y conceptos para editar con campos grandes.", "subtitle", wrap=True))
        heading.addWidget(title, 1)
        self.demo_label = label("Datos de demostración", "demoTitle")
        self.demo_label.setVisible(self.invoice["synthetic"])
        heading.addWidget(self.demo_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        heading.addSpacing(6)
        heading.addWidget(button("Datos y conceptos", self.edit_fields, symbol="pencil", role="primary"))
        layout.addLayout(heading)
        toolbar = row()
        toolbar.addWidget(button("Añadir concepto", lambda: self.add_line("service"), symbol="plus", role="small"))
        toolbar.addWidget(button("Añadir nota", lambda: self.add_line("note"), symbol="file-description", role="small"))
        self.remove_button = button("Quitar línea", self.remove_line, symbol="trash", role="small")
        self.remove_button.setEnabled(False)
        toolbar.addWidget(self.remove_button)
        self.move_up_button = button("↑", lambda: self.move_line(-1), role="small")
        self.move_down_button = button("↓", lambda: self.move_line(1), role="small")
        for control, name in ((self.move_up_button, "Subir concepto o nota"), (self.move_down_button, "Bajar concepto o nota")):
            control.setAccessibleName(name)
            control.setToolTip(name)
            control.setEnabled(False)
            control.setFixedWidth(38)
            toolbar.addWidget(control)
        toolbar.addStretch()
        toolbar.addWidget(segments([button("Página", lambda: self.canvas.fit("page"), role="segment"),
                                    button("Ancho", lambda: self.canvas.fit("width"), role="segment")]))
        zoom_out, zoom_in = (button(text, lambda _=False, n=factor: self.canvas.change_zoom(n), role="small")
                             for text, factor in (("−", .85), ("+", 1.15)))
        for control, name in ((zoom_out, "Reducir"), (zoom_in, "Ampliar")):
            control.setAccessibleName(name)
            control.setToolTip(name)
            control.setFixedWidth(38)
        toolbar.addWidget(zoom_out)
        self.zoom_label = label("100 %", "muted")
        toolbar.addWidget(self.zoom_label)
        toolbar.addWidget(zoom_in)
        layout.addLayout(toolbar)
        body = row(spacing=14)
        self.canvas = InvoiceCanvas(self)
        body.addWidget(self.canvas, 1)
        inspector = card()
        side = column(inspector, 14, 10)
        side.addWidget(label("Empresa cliente", "section"))
        from .management_ui import ContactCombo
        self.customer_combo = ContactCombo(self.store.business)
        self.customer_combo.setAccessibleName("Rellenar factura con una empresa cliente guardada")
        side.addWidget(self.customer_combo)
        side.addWidget(button("Guardar / editar ficha", self.save_customer, symbol="user", role="small"))
        side.addWidget(label("Plazo de pago", "field"))
        self.payment_days = QSpinBox()
        self.payment_days.setRange(0, 730)
        self.payment_days.setSuffix(" días")
        self.payment_days.setAccessibleName("Plazo de pago en días")
        side.addWidget(self.payment_days)
        presets = row()
        for days in (60, 90, 120):
            presets.addWidget(button(str(days), lambda _=False, n=days: self.change_term(n), role="small"), 1)
        side.addLayout(presets)
        side.addWidget(label("Fecha real del anticipo", "field"))
        self.advance_date = calendar_popup(QDateEdit(QDate.currentDate()))
        self.advance_date.setMaximumDate(QDate.currentDate())
        self.advance_date.setAccessibleName("Fecha real de recepción del anticipo")
        self.advance_confirmed = CheckBox("Fecha de anticipo confirmada")
        side.addWidget(self.advance_date)
        side.addWidget(self.advance_confirmed)
        side.addWidget(label("Campos de la factura", "section"))
        self.field_combo = QComboBox()
        self.field_combo.setAccessibleName("Elegir campo para editar sobre la factura")
        side.addWidget(self.field_combo)
        side.addWidget(button("Editar campo", self.edit_selected, symbol="pencil"))
        side.addWidget(label("Intro aplica los cambios. En textos con varias líneas, usa Ctrl+Intro. Esc cancela la edición.", "muted", wrap=True))
        self.guides = CheckBox("Mostrar campos editables")
        self.guides.setChecked(True)
        self.guides.toggled.connect(self.toggle_guides)
        side.addWidget(self.guides)
        self.page_count = label("", "muted")
        side.addWidget(self.page_count)
        side.addStretch()
        self.total_heading = label("Total de la factura", "section")
        side.addWidget(self.total_heading)
        self.total_label = label("", "profitValue")
        side.addWidget(self.total_label)
        self.totals_label = label("", "muted", wrap=True)
        side.addWidget(self.totals_label)
        self.message = label("", "muted", wrap=True)
        self.message.setMinimumHeight(55)
        side.addWidget(self.message)
        self.draft_button = button("Guardar borrador", self.save_draft, symbol="device-floppy")
        side.addWidget(self.draft_button)
        self.generate_button = button("Generar y guardar PDF", self.save_pdf, symbol="file-description", role="primary")
        side.addWidget(self.generate_button)
        self.close_button = button("Cerrar", self.reject)
        side.addWidget(self.close_button)
        inspector_scroll = QScrollArea()
        inspector_scroll.setWidgetResizable(True)
        inspector_scroll.setFrameShape(QFrame.Shape.NoFrame)
        inspector_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inspector_scroll.setWidget(inspector)
        right = QWidget()
        right.setFixedWidth(308)
        right_layout = column(right, spacing=10)
        right_layout.addWidget(inspector_scroll, 1)
        actions_panel = card()
        actions_layout = column(actions_panel, 12, 6)
        # Los controles de emisión siempre quedan visibles, aunque se desplace la ficha.
        for control in (self.total_heading, self.total_label, self.message, self.draft_button, self.generate_button, self.close_button):
            side.removeWidget(control)
        self.message.setMinimumHeight(0)
        self.message.setMaximumHeight(50)
        actions_layout.addWidget(self.total_heading)
        actions_layout.addWidget(self.total_label)
        actions_layout.addWidget(self.message)
        draft_actions = row()
        draft_actions.addWidget(self.draft_button, 1)
        draft_actions.addWidget(self.close_button)
        actions_layout.addLayout(draft_actions)
        actions_layout.addWidget(self.generate_button)
        right_layout.addWidget(actions_panel)
        body.addWidget(right)
        layout.addLayout(body, 1)
        self.customer_combo.activated.connect(self.select_customer)
        self.customer_combo.lineEdit().editingFinished.connect(lambda: QTimer.singleShot(0, self.refresh_customers))
        self.payment_days.valueChanged.connect(self.change_term)
        self.advance_date.dateChanged.connect(self.change_advance_date)
        self.advance_confirmed.toggled.connect(self.change_advance_date)
        self.publish_preview(self.invoice, *render_invoice(self.invoice, store.project_root))
        # La geometría inicial del viewport queda fijada al mostrar el diálogo.
        QTimer.singleShot(0, self.initial_view)

    def initial_view(self):
        self.canvas.apply_zoom()
        self.canvas.verticalScrollBar().setValue(self.canvas.verticalScrollBar().minimum())

    def edit_fields(self):
        if self.canvas.finish_edit():
            InvoiceFieldsDialog(self).exec()

    def publish_preview(self, invoice, data, fields):
        self.invoice, self.pdf_bytes, self.fields = invoice, data, fields
        self.canvas.set_document(data, fields)
        selected = self.field_combo.currentData()
        self.field_combo.clear()
        unique = {}
        for page_fields in fields:
            for field in page_fields:
                unique.setdefault(field.key, field)
        for key, field in unique.items():
            title = f"{key[1]+1} · {field.title}" if key[0] == "lines" else field.title
            self.field_combo.addItem(title, key)
        index = self.field_combo.findData(selected)
        self.field_combo.setCurrentIndex(max(0, index))
        pages = "1 página" if len(fields) == 1 else f"{len(fields)} páginas"
        self.page_count.setText(f"{pages} · Formato A4 del modelo")
        totals = invoice_totals(invoice)
        self.total_label.setText(format_money(totals["total"]))
        self.totals_label.setText(f"Base: {format_money(totals['base'])}\nIVA: {format_money(totals['vat'])}\nAnticipos: {format_money(totals['advances'])}")
        self.payment_days.blockSignals(True)
        self.payment_days.setValue(max(0, (date.fromisoformat(invoice["due_date"])-date.fromisoformat(invoice["date"])).days))
        self.payment_days.blockSignals(False)
        for control in (self.advance_date, self.advance_confirmed):
            control.blockSignals(True)
            control.setEnabled(totals["advances"] > 0)
        self.advance_confirmed.setChecked(bool(invoice.get("advance_date")))
        if invoice.get("advance_date"):
            self.advance_date.setDate(QDate.fromString(invoice["advance_date"], "yyyy-MM-dd"))
        for control in (self.advance_date, self.advance_confirmed):
            control.blockSignals(False)
        self.generate_button.setText("Guardar nueva versión PDF" if invoice.get("_revision") else "Generar y guardar PDF")
        required = [title for key, title in (("name", "nombre"), ("address", "dirección"), ("nif", "CIF/NIF")) if not invoice["customer"][key]]
        self.message.setText("Completa " + " y ".join(required) + " del cliente sobre la hoja." if required else "Vista previa actualizada. El PDF guardará exactamente esta versión.")
        self.refresh_customers()

    def prepare_edit(self, field, text):
        candidate = copy.deepcopy(self.invoice)
        try:
            target = candidate
            for key in field.key[:-1]:
                target = target[key]
            key = field.key[-1]
            if field.numeric:
                text = str(parse_decimal(text, field_name=field.title))
            elif key in ("date", "due_date", "shipping_date"):
                text = iso_date(text)
            if field.key == ("date",):
                term = max(0, (date.fromisoformat(candidate["due_date"])-date.fromisoformat(candidate["date"])).days)
                candidate["due_date"] = (date.fromisoformat(text)+timedelta(days=term)).isoformat()
            target[key] = text
            if field.key[:1] == ("customer",):
                candidate["contact_id"] = None
            candidate = normalize_invoice(candidate)
            return candidate, *render_invoice(candidate, self.store.project_root)
        except (OSError, ValueError, ArithmeticError, RuntimeError) as exc:
            self.message.setText(str(exc))
            return None

    def refresh_customers(self):
        self.customer_combo.refresh()
        index = self.customer_combo.findData(self.invoice.get("contact_id"))
        if index < 0:
            self.customer_combo.clear()
        else:
            self.customer_combo.setCurrentIndex(index)
            self.customer_combo.setEditText(self.customer_combo.itemText(index))
            self.customer_combo.show_name()

    def select_customer(self, *_):
        contact = self.customer_combo.selected_contact()
        if contact and self.canvas.finish_edit():
            candidate = copy.deepcopy(self.invoice)
            candidate.update(contact_id=contact["id"], customer={key: contact[key] for key in ("name", "address", "nif", "code")},
                             due_date=(date.fromisoformat(candidate["date"])+timedelta(days=contact["payment_days"])).isoformat(),
                             payment_method=f"{contact['payment_method']} · {contact['payment_days']} días")
            self.apply_candidate(candidate)

    def save_customer(self):
        if not self.canvas.finish_edit():
            return
        from .management_ui import ContactDialog
        contact = self.store.business.contact(self.invoice.get("contact_id"))
        values = dict(contact or {}, **self.invoice["customer"])
        values.update(payment_days=self.payment_days.value())
        if not values.get("payment_method"):
            values["payment_method"] = "Transferencia"
        dialog = ContactDialog(self.store.business, self, values)
        if dialog.exec():
            self.invoice["contact_id"] = dialog.result_contact["id"]
            self.refresh_customers()
            self.select_customer()

    def change_term(self, days):
        if not self.canvas.finish_edit():
            return
        candidate = copy.deepcopy(self.invoice)
        candidate["due_date"] = (date.fromisoformat(candidate["date"])+timedelta(days=days)).isoformat()
        contact = self.store.business.contact(candidate.get("contact_id"))
        method = contact["payment_method"] if contact else "Transferencia"
        candidate["payment_method"] = f"{method} · {days} días"
        self.apply_candidate(candidate)

    def change_advance_date(self, *_):
        if not self.canvas.finish_edit():
            return
        candidate = copy.deepcopy(self.invoice)
        candidate["advance_date"] = self.advance_date.date().toString("yyyy-MM-dd") if self.advance_confirmed.isChecked() else None
        self.apply_candidate(candidate)

    def apply_candidate(self, candidate):
        try:
            candidate = normalize_invoice(candidate)
            self.publish_preview(candidate, *render_invoice(candidate, self.store.project_root))
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self.publish_preview(self.invoice, self.pdf_bytes, self.fields)
            self.message.setText(str(exc))

    def select_field(self, field):
        self.selected_line = field.key[1] if field.key[0] == "lines" else None
        self.remove_button.setEnabled(self.selected_line is not None)
        self.move_up_button.setEnabled(self.selected_line is not None and self.selected_line > 0)
        self.move_down_button.setEnabled(self.selected_line is not None and self.selected_line < len(self.invoice["lines"])-1)
        index = self.field_combo.findData(field.key)
        if index >= 0:
            self.field_combo.setCurrentIndex(index)

    def edit_selected(self):
        self.canvas.edit_key(self.field_combo.currentData())

    def toggle_guides(self, visible):
        self.canvas.guides = visible
        self.canvas.scene().update()

    def add_line(self, kind):
        if not self.canvas.finish_edit():
            return
        candidate = copy.deepcopy(self.invoice)
        value = {"kind": kind, "code": "", "description": "Nuevo concepto" if kind == "service" else "Nueva nota"}
        if kind == "service":
            vat = next(line["vat"] for line in self.invoice["lines"] if line["kind"] == "service")
            value.update(quantity="1", unit_price="0", vat=vat)
        index = self.selected_line+1 if self.selected_line is not None else len(candidate["lines"])
        candidate["lines"].insert(index, value)
        try:
            candidate = normalize_invoice(candidate)
            self.publish_preview(candidate, *render_invoice(candidate, self.store.project_root))
            self.canvas.edit_key(("lines", index, "description"))
        except (OSError, ValueError, RuntimeError) as exc:
            self.message.setText(str(exc))

    def remove_line(self):
        if not self.canvas.finish_edit() or self.selected_line is None:
            return
        candidate = copy.deepcopy(self.invoice)
        candidate["lines"].pop(self.selected_line)
        try:
            candidate = normalize_invoice(candidate)
            self.publish_preview(candidate, *render_invoice(candidate, self.store.project_root))
            self.selected_line = None
            self.remove_button.setEnabled(False)
            self.move_up_button.setEnabled(False)
            self.move_down_button.setEnabled(False)
        except (ValueError, RuntimeError) as exc:
            self.message.setText(str(exc))

    def move_line(self, offset):
        if not self.canvas.finish_edit() or self.selected_line is None:
            return
        index, destination = self.selected_line, self.selected_line+offset
        if not 0 <= destination < len(self.invoice["lines"]):
            return
        candidate = copy.deepcopy(self.invoice)
        candidate["lines"][index], candidate["lines"][destination] = candidate["lines"][destination], candidate["lines"][index]
        self.publish_preview(candidate, *render_invoice(candidate, self.store.project_root))
        area = next(area for area in self.canvas.areas if area.field.key == ("lines", destination, "description"))
        self.select_field(area.field)
        self.canvas.ensureVisible(area, 20, 30)

    def save_draft(self):
        if not self.canvas.finish_edit():
            return False
        try:
            self.store.save_draft(self.invoice)
            self.saved_digest = invoice_digest(self.invoice)
            self.message.setText("Borrador guardado. Puedes continuar desde Facturas y cobros → Borradores.")
            return True
        except (OSError, ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Borrador", str(exc))
            return False

    def save_pdf(self):
        if not self.canvas.finish_edit():
            return
        try:
            self.final_path = self.store.save_final(self.invoice, self.pdf_bytes)
            self.saved_digest = invoice_digest(self.invoice)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self.message.setText(str(exc))
            return
        self.accept()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.final_path.resolve())))

    def reject(self):
        if not self.canvas.finish_edit():
            return
        if invoice_digest(self.invoice) != self.saved_digest:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Factura sin guardar")
            dialog.setText("¿Quieres conservar los cambios de esta factura?")
            save = dialog.addButton("Guardar borrador", QMessageBox.ButtonRole.AcceptRole)
            dialog.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
            cancel = dialog.addButton("Seguir editando", QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(save)
            dialog.setEscapeButton(cancel)
            dialog.exec()
            if dialog.clickedButton() is cancel or (dialog.clickedButton() is save and not self.save_draft()):
                return
        super().reject()


class InvoiceHistoryDialog(QDialog):
    def __init__(self, store, parent=None, budget_id=None):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle("BJC DOVIER · Facturas guardadas")
        if parent is None:
            self.setStyleSheet(stylesheet())
        self.resize(900, 520)
        layout = column(self, 22, 12)
        layout.addWidget(label("Facturas guardadas", "pageTitle"))
        layout.addWidget(label("Consulta el PDF final o crea una copia editable con otro número.", "subtitle"))
        self.records, errors = store.list_records(budget_id)
        self.table = DataTable([("Número", 160), ("Fecha", 110), ("Cliente", 330), ("Total con IVA", 160)], stretch=2)
        self.table.fill([(r["number"], display_date(r["date"]), r["customer"]["name"], format_money(invoice_totals(r)["total"]))
                         for r in self.records], [r["number"] for r in self.records], numeric=(3,))
        self.table.doubleClicked.connect(self.open_pdf)
        layout.addWidget(self.table, 1)
        if not self.records:
            layout.addWidget(label("Todavía no hay facturas guardadas.", "muted"))
        if errors:
            layout.addWidget(label(f"{len(errors)} documento(s) no se pudieron leer y se han conservado.", "muted"))
        actions = row()
        for control in (button("Ver PDF", self.open_pdf, symbol="eye", role="primary"),
                        button("Crear copia editable", self.edit_copy, symbol="pencil"),
                        button("Abrir carpeta", self.open_folder, symbol="folder")):
            control.setEnabled(bool(self.records))
            actions.addWidget(control)
        actions.addStretch()
        actions.addWidget(button("Cerrar", self.accept))
        layout.addLayout(actions)
        if self.records:
            self.table.selectRow(0)

    def selected(self):
        value = self.table.selected_id()
        return next((record for record in self.records if record["number"] == value), None)

    def open_pdf(self, *_):
        record = self.selected()
        if record:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.pdf_path(record).resolve())))

    def open_folder(self):
        record = self.selected()
        if record:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.store.pdf_path(record).parent.resolve())))

    def edit_copy(self):
        record = self.selected()
        if record:
            try:
                candidate = self.store.duplicate_invoice(record)
                editor = InvoiceDialog(candidate, self.store, self)
                editor.exec()
                if editor.final_path:
                    self.accept()
                editor.deleteLater()
            except (OSError, ValueError, RuntimeError) as exc:
                QMessageBox.warning(self, "Copia editable", str(exc))
