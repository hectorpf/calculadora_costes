"""Ventana de trabajo de BJC Gestión."""

import json
import os
import sqlite3
import sys
import webbrowser
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QEvent, QLibraryInfo, QLocale, Qt, QTimer, QTranslator, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QFontMetrics, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox, QApplication, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout,
    QLineEdit, QMenu, QMessageBox, QScrollArea, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .calculator import calculate_budget, format_money, format_number, line_cost, parse_decimal, parse_quantity
from .business import search_key
from .catalog import load_catalog
from .documents import export_budget
from .invoice import InvoiceStore, company_config, invoice_from_budget
from .invoice_ui import InvoiceDialog
from .management_ui import ContactCombo, ContactDialog, ContactsPage, DashboardPage, InvoicesPage, SearchCombo
from .models import BudgetLine
from .storage import BudgetStore, lines_from_record, write_json
from .popups import MenuSkin, Select
from .theme import ASSETS, PROJECT_ROOT, TYPE, prepare_application
from .ui_widgets import (
    DataTable, PriceHeader, Sidebar, StepSeal, Surface, button, card, clearable, icon, image_label, label, page_header,
    segments, set_property, set_tone, tighten,
)

MODES = {"Sobre el coste": "markup", "Margen sobre venta": "margin"}


def vbox(parent=None, margin=0, spacing=0):
    layout = QVBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return layout


def hbox(parent=None, margin=0, spacing=0):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(spacing)
    return layout


class PageStack(QStackedWidget):
    """Las páginas ocultas no agrandan la vista activa ni su desplazamiento."""
    def hasHeightForWidth(self):
        return False

    def heightForWidth(self, width):
        return -1


class BudgetNumber(QLineEdit):
    """Al entrar con el ratón, sustituir la cifra propuesta. Dentro del campo se puede corregir."""
    first_click = True

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.first_click = True
        self.setModified(False)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if (self.first_click and not self.isModified() and event.button() == Qt.MouseButton.LeftButton
                and not event.modifiers() and not self.hasSelectedText()):
            self.selectAll()
        self.first_click = False


class CostCalculatorWindow(Surface):
    def __init__(self, *, project_root=PROJECT_ROOT, storage_dir=None):
        super().__init__()
        self.project_root = Path(project_root)
        default_dir = (Path(os.environ["LOCALAPPDATA"]) / "BJC Dovier" / "Gestion"
                       if getattr(sys, "frozen", False) else self.project_root / "output")
        self.storage_dir = Path(storage_dir or os.environ.get("CALCULADORA_COSTES_DATA_DIR", default_dir))
        self.store = BudgetStore(self.storage_dir)
        self.invoice_store = InvoiceStore(self.storage_dir, self.project_root)
        self.business = self.invoice_store.business
        self.sample_catalog = self.project_root / "data" / "productos_sinteticos.xlsx"
        self.catalog_path = self.sample_catalog
        self.preferences_error = ""
        prefs = self.storage_dir / "preferencias.json"
        if prefs.exists():
            try:
                self.catalog_path = Path(json.loads(prefs.read_text(encoding="utf-8"))["catalog_path"])
            except (OSError, ValueError, KeyError, TypeError):
                self.preferences_error = "No se pudo leer la configuración anterior. Se han cargado las tarifas de ejemplo."
        try:
            self.products = load_catalog(self.catalog_path)
        except (OSError, ValueError) as exc:
            default = self.sample_catalog
            if self.catalog_path == default:
                raise
            self.catalog_path, self.products = default, load_catalog(default)
            self.preferences_error = f"No se pudo abrir el Excel seleccionado. {exc}\nSe han cargado las tarifas de ejemplo. En Tarifas puedes elegir otro Excel."
        example = self.products if self.catalog_path == self.sample_catalog else load_catalog(self.sample_catalog)
        self.example_prices = {p.code.casefold(): (p.fixed_cost, p.unit_cost) for p in example}
        self.example_product = next((p for p in example if p.code == "EN001" and p.active), None)
        self.lines, self.result, self.saved_record = [], None, None
        self.source_id = None
        self._sample_prices = False
        self.records = []
        self._loading = False
        self.setWindowTitle("BJC DOVIER SL · Gestión")
        self.setWindowIcon(QIcon(str(ASSETS / "brand" / "sello.png")))
        area = QApplication.primaryScreen().availableGeometry()
        self.setMinimumSize(min(895, area.width()-30), min(520, area.height()-55))
        self.resize(min(1320, area.width()-36), min(790, area.height()-54))
        self.move(area.center().x() - self.width() // 2, area.center().y() - self.height() // 2)
        self._shell()
        self._budget_page()
        self._catalog_page()
        self._history_page()
        self.invoices_page = InvoicesPage(self)
        self.dashboard_page = DashboardPage(self)
        self.contacts_page = ContactsPage(self)
        for key, page in (("invoices", self.invoices_page), ("dashboard", self.dashboard_page), ("contacts", self.contacts_page)):
            self.pages.addWidget(page)
            self.views[key] = page
        self._connect_inputs()
        self.dashboard_page.tabs.currentChanged.connect(
            lambda tab: self._active_navigation("expenses" if tab else "dashboard"))
        self._show_data_status()
        self.show_page("budget")
        self._focus_search()
        for sequence, action in (("Ctrl+N", self.clear_budget), ("Ctrl+F", self._focus_search),
                                 ("Ctrl+S", self._save_shortcut), ("F1", self.open_guide)):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(action)
        if self.preferences_error:
            QTimer.singleShot(0, lambda: QMessageBox.warning(self, "Configuración", self.preferences_error))

    def _shell(self):
        outer = vbox(self)
        self.surface = QWidget()
        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.content_scroll.setWidget(self.surface)
        self.content_scroll.viewport().setAutoFillBackground(False)
        self.surface.setAutoFillBackground(False)
        body = hbox(self.surface)
        # La navegación queda fija aunque el formulario necesite desplazamiento.
        self.sidebar = Sidebar()
        self.sidebar.setFixedWidth(220)
        side = vbox(self.sidebar, spacing=4)
        self.brand = QWidget()
        self.brand.setAccessibleName("BJC DOVIER SL")
        lockup = hbox(self.brand, spacing=9)
        lockup.addWidget(image_label(ASSETS / "brand" / "sello.png", 42))
        name = vbox(spacing=1)
        name.addStretch()
        name.addWidget(image_label(ASSETS / "brand" / "rotulo-blanco.png", 13, "blue600"))
        caption = label("Gestión", "navGroup")
        caption.setStyleSheet("padding-left:0;")
        caption.setIndent(0)
        name.addWidget(caption)
        name.addStretch()
        lockup.addLayout(name)
        lockup.addStretch()
        self.brand.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        side.addWidget(self.brand)
        self.navigation, self.nav_groups, self.nav_dividers = {}, [], []
        for group, entries in (
            ("Trabajo", (("budget", "Presupuesto", "file-description"), ("history", "Guardados", "folder"),
                         ("contacts", "Clientes", "user"))),
            ("Administración", (("invoices", "Facturas y cobros", "notes"), ("expenses", "Gastos y pagos", "calendar"),
                                ("dashboard", "Resumen mensual", "chart-bar"))),
            ("Precios", (("catalog", "Tarifas", "cube"),)),
        ):
            divider = QWidget()
            vbox(divider).addWidget(card("navDivider"))
            side.addWidget(divider)
            self.nav_dividers.append(divider)
            heading = label(group, "navGroup")
            heading.setFixedHeight(34)
            heading.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
            side.addWidget(heading)
            self.nav_groups.append(heading)
            for key, text, symbol in entries:
                control = button(text, lambda _checked=False, page=key: self.navigate(page),
                                 symbol=symbol, role="nav", size=19)
                control.setAccessibleName(text if key != "history" else "Presupuestos guardados")
                control.setCheckable(True)
                side.addWidget(control)
                self.navigation[key] = control
        side.addStretch()
        self.guide_button = button("Guía rápida", self.open_guide, symbol="book", role="nav", size=19)
        self.guide_button.setToolTip("Abrir la guía en PDF (F1)")
        side.addWidget(self.guide_button)
        self.data_button = button("Mis datos y copias", self.open_data, symbol="database", role="nav", size=19)
        side.addWidget(self.data_button)
        side.addSpacing(4)
        self.data_status = label("", "sidebarNote")
        self.data_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self.data_status)
        middle = hbox()
        middle.addWidget(self.sidebar)
        middle.addWidget(self.content_scroll, 1)
        outer.addLayout(middle, 1)
        self.pages = PageStack()
        self.pages.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        body.addWidget(self.pages, 1)
        self.views = {}

    @property
    def using_sample(self):
        return self.catalog_path.resolve() == self.sample_catalog.resolve() or all(
            self.example_prices.get(p.code.casefold()) == (p.fixed_cost, p.unit_cost) for p in self.products if p.active)

    def _show_data_status(self):
        self.data_status.setText("Tarifas de ejemplo" if self.using_sample else "Facturación DEMO")
        self.data_status.setToolTip("Los datos se guardan en este equipo. Revisa las tarifas antes de preparar una oferta real.")

    def _focus_search(self):
        fields = {"budget": self.customer, "history": self.history_search, "contacts": self.contacts_page.search,
                  "invoices": self.invoices_page.search, "catalog": self.search}
        field = fields.get(self.current_page)
        if field:
            field.setFocus()
            (field.lineEdit() if isinstance(field, QComboBox) else field).selectAll()

    def _active_navigation(self, key):
        for name, control in self.navigation.items():
            control.setChecked(key == name)
        self.sidebar.select(self.navigation[key])

    def open_guide(self):
        path = self.project_root / "docs" / "Guia-rapida-BJC.pdf"
        if not path.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
            QMessageBox.information(self, "Guía rápida", "No se pudo abrir la guía. Comprueba el visor de PDF de Windows.")

    def open_data(self):
        from .backup_ui import DataDialog
        DataDialog(self).exec()

    def _page(self, key, title, subtitle):
        page = QWidget()
        layout = vbox(page, spacing=16)
        layout.setContentsMargins(28, 18, 28, 18)
        heading_label = label(title, "pageTitle")
        description = label(subtitle, "subtitle", wrap=True)
        header = page_header(heading_label, description)
        if key == "budget":
            self.budget_title, self.budget_hint = heading_label, description
        elif key == "catalog":
            self.catalog_hint = description
        layout.addLayout(header)
        self.pages.addWidget(page)
        self.views[key] = page
        return layout, header.itemAt(0).layout()

    def _field(self, text):
        return label(text, "field")

    def _step(self, number, title, *, inverse=False):
        layout = hbox(spacing=9)
        self.steps[number] = StepSeal(number, inverse=inverse)
        layout.addWidget(self.steps[number])
        layout.addWidget(label(title, "heroTitle" if inverse else "section"), 1)
        return layout

    def _budget_page(self):
        page, header = self._page("budget", "Nuevo presupuesto", "Empieza por el cliente y añade los servicios del trabajo.")
        self.steps, self.field_groups = {}, []
        self.start_button = button("Nuevo", self.clear_budget, symbol="plus")
        self.start_button.setToolTip("Empezar un presupuesto nuevo (Ctrl+N)")
        self.example_button = button("Probar ejemplo", self.load_example, symbol="eye")
        header.addWidget(self.example_button)
        self.saved_tools = QWidget()
        more = hbox(self.saved_tools, spacing=8)
        self.preview_button = button("Costes internos", self.open_summary, symbol="eye")
        self.preview_button.setToolTip("Solo para la empresa. Incluye costes y beneficio.")
        self.invoice_button = button("Facturar…", self.open_invoice, symbol="notes")
        self.invoice_button.setToolTip("Revisar los datos antes de generar la factura.")
        more.addWidget(self.preview_button)
        more.addWidget(self.invoice_button)
        header.addWidget(self.saved_tools)
        header.addWidget(self.start_button)
        body = self.budget_body = hbox(spacing=20)
        page.addLayout(body, 1)
        left = card("sheet")
        left_column = vbox(left, spacing=10)
        body.addWidget(left, 1)

        info = vbox(spacing=7)
        title_row = self._step(1, "Cliente y trabajo")
        self.contact_button = button("Nuevo cliente", self.budget_contact, symbol="user", role="small")
        title_row.addWidget(self.contact_button)
        info.addLayout(title_row)
        fields = hbox(spacing=14)
        self.customer = ContactCombo(self.business)
        self.customer.setAccessibleName("Cliente. Busca por nombre, NIF o código")
        self.title = QLineEdit()
        self.title.setAccessibleName("Trabajo o referencia")
        self.title.setPlaceholderText("Ej. Catálogo de primavera")
        self.title.setMaxLength(200)
        self.title.returnPressed.connect(self._focus_service)
        self.title.editingFinished.connect(lambda: self.title.setCursorPosition(0))
        self.title.textChanged.connect(self.title.setToolTip)
        for text, control in (("Cliente", self.customer), ("Trabajo (opcional)", self.title)):
            group = vbox(None, spacing=6)
            group.addWidget(self._field(text))
            group.addWidget(control)
            fields.addLayout(group, 1)
            self.field_groups.append(group)
        info.addLayout(fields)
        left_column.addLayout(info)
        left_column.addWidget(card("divider"))
        add_layout = vbox(spacing=6)
        service_heading = self._step(2, "Servicios")
        self.repeat_button = button("", self._repeat_quantity, role="small", symbol="copy")
        self.repeat_button.hide()
        service_heading.addWidget(self.repeat_button)
        add_layout.addLayout(service_heading)
        inputs = hbox(spacing=12)
        service = vbox(None, spacing=6)
        service.addWidget(self._field("Buscar servicio"))
        self.product_combo = SearchCombo()
        self.product_combo.lineEdit().setPlaceholderText("Nombre o código del servicio")
        self.product_combo.lineEdit().editingFinished.connect(self._service_at_start)
        self.product_combo.lineEdit().setAccessibleName("Buscar servicio por nombre o código")
        self.product_combo.setMinimumContentsLength(6)
        self.product_combo.setAccessibleName("Servicio")
        service.addWidget(self.product_combo)
        inputs.addLayout(service, 1)
        quantity = vbox(None, spacing=6)
        self.quantity_label = self._field("Cantidad")
        quantity.addWidget(self.quantity_label)
        self.quantity = BudgetNumber()
        self.quantity.setAccessibleName("Cantidad")
        self.quantity.setPlaceholderText("Ej. 500")
        self.quantity.setMaxLength(13)
        self.quantity.setFixedWidth(112)
        clearable(self.quantity)
        self.quantity.returnPressed.connect(self.add_line)
        quantity.addWidget(self.quantity)
        inputs.addLayout(quantity)
        self.field_groups += [service, quantity]
        self.add_button = button("Añadir", self.add_line, symbol="plus", role="primary")
        self.add_button.setToolTip("Añadir el servicio al presupuesto (Intro desde Cantidad)")
        inputs.addWidget(self.add_button, alignment=Qt.AlignmentFlag.AlignBottom)
        add_layout.addLayout(inputs)
        self.product_hint = label("", "muted", wrap=True)
        add_layout.addWidget(self.product_hint)
        left_column.addLayout(add_layout)
        services_layout = vbox(spacing=8)
        self.service_count = label("Servicios del presupuesto", "field")
        services_layout.addWidget(self.service_count)
        self.undo_button = button("Deshacer", self.undo_line, role="small")
        self.undo_button.hide()
        self.line_table = DataTable([("Servicio", 185), ("Cantidad", 84), ("Fijo", 84),
                                     ("Coste/ud.", 88), ("Coste total", 108)], strong=0)
        self.line_table.setAccessibleName("Servicios del presupuesto. Pulsa Intro para editar la cantidad")
        self.line_table.setMinimumHeight(83)
        self.line_table.doubleClicked.connect(lambda _index: self.edit_quantity())
        self.line_table.itemSelectionChanged.connect(self._line_selection)
        self.line_table.set_empty("list", "Todavía no hay servicios. Elige uno, escribe la cantidad y pulsa Añadir.")
        services_layout.addWidget(self.line_table, 1)
        footer = hbox(spacing=10)
        self.edit_line_button = button("Editar cantidad", self.edit_quantity, symbol="pencil", role="small")
        self.remove_line_button = button("Quitar", self.remove_line, symbol="trash", role="small")
        footer.addWidget(self.edit_line_button)
        footer.addWidget(self.remove_line_button)
        footer.addWidget(self.undo_button)
        footer.addStretch()
        self.fixed_note = label("Un coste fijo por servicio", "muted")
        footer.addWidget(self.fixed_note)
        self.review_prices_button = button("Revisar tarifas", self.review_prices, role="alert")
        self.review_prices_button.setToolTip("Alguna tarifa es distinta de la que figura en el presupuesto.")
        footer.addWidget(self.review_prices_button)
        services_layout.addLayout(footer)
        left_column.addLayout(services_layout, 1)
        self._previous_lines = None
        self.budget_layouts = (page, left_column, info, add_layout, services_layout)

        self.summary_panel = card("sheet")
        self.summary_panel.setFixedWidth(318)
        panel = vbox(self.summary_panel, 1)
        self.price_header = PriceHeader()
        total_layout = vbox(self.price_header)
        total_layout.addLayout(self._step(3, "Precio de venta", inverse=True))
        total_layout.addSpacing(6)
        self.total_caption = label("Total sin IVA", "heroCaption")
        total_layout.addWidget(self.total_caption)
        self.metrics = {"total": label("—", "totalValue")}
        self.metrics["total"].setAccessibleName("Total sin IVA")
        total_layout.addWidget(self.metrics["total"])
        panel.addWidget(self.price_header)
        summary = vbox(None, spacing=8)
        panel.addLayout(summary, 1)
        self.cost_details = []
        costs = QWidget()
        costs.setProperty("role", "expense")
        costs_layout = self.costs_layout = vbox(costs, spacing=3)
        for key, text in (("fixed", "Preparación"), ("variable", "Costes variables"), ("base", "Coste total")):
            line = hbox()
            role = "costStrong" if key == "base" else "subtitle"
            caption = label(text, role)
            line.addWidget(caption)
            self.metrics[key] = label("—", "expenseStrong" if key == "base" else "expenseText")
            if key != "base":
                self.cost_details.extend((caption, self.metrics[key]))
            line.addWidget(self.metrics[key], 1, alignment=Qt.AlignmentFlag.AlignRight)
            costs_layout.addLayout(line)
        summary.addWidget(costs)
        summary.addWidget(card("divider"))
        self.benefit_caption = label("Beneficio", "field")
        benefit_field = vbox(None, spacing=6)
        benefit_field.addWidget(self.benefit_caption)
        self.field_groups.append(benefit_field)
        benefit = hbox(spacing=6)
        self.benefit_percent = BudgetNumber("25")
        self.benefit_percent.setAccessibleName("Porcentaje de beneficio")
        self.benefit_percent.setFixedWidth(64)
        self.benefit_percent.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.benefit_percent.setMaxLength(12)
        self.benefit_percent.setToolTip("Puedes escribir el porcentaje que necesites. El margen sobre venta debe ser inferior al 100 %.")
        benefit.addWidget(self.benefit_percent)
        benefit.addWidget(label("%", "field"))
        benefit.addSpacing(4)
        self.benefit_mode = Select()
        self.benefit_mode.setObjectName("benefitMode")
        self.benefit_mode.addItems(MODES)
        self.benefit_mode.setAccessibleName("Cómo calcular el beneficio")
        self.benefit_mode.setToolTip("Sobre el coste suma el porcentaje al coste. Margen sobre venta reserva ese porcentaje del precio final.")
        benefit.addWidget(self.benefit_mode, 1)
        benefit_field.addLayout(benefit)
        summary.addLayout(benefit_field)
        self.presets = {}
        for value in (10, 25, 50, 100, 300):
            preset = button(f"{value} %", lambda _checked=False, n=value: self._choose_benefit(n), role="segment")
            preset.setCheckable(True)
            self.presets[value] = preset
        self.preset_bar = segments(self.presets.values(), tight=True)
        summary.addWidget(self.preset_bar)
        self.gain_panel = card("gain")
        profit_text = vbox(self.gain_panel, spacing=0)
        gain = hbox()
        self.gain_caption = label("Beneficio previsto", "success")
        gain.addWidget(self.gain_caption)
        self.metrics["benefit"] = label("—", "profitValue")
        gain.addWidget(self.metrics["benefit"], 1, alignment=Qt.AlignmentFlag.AlignRight)
        profit_text.addLayout(gain)
        for key in ("markup", "margin"):
            self.metrics[key] = label("", "profitCaption")
            profit_text.addWidget(self.metrics[key])
        summary.addWidget(self.gain_panel)
        summary.addStretch()
        self.compact_job = label("", "field")
        summary.addWidget(self.compact_job)
        self.status = label("", "muted", wrap=True)
        self.status.setAccessibleName("Estado del presupuesto")
        summary.addWidget(self.status)
        self.save_button = button("Guardar presupuesto", self.save_budget, symbol="device-floppy", role="primary")
        self.save_button.setToolTip("Guardar este presupuesto (Ctrl+S)")
        self.offer_button = button("Ver PDF del cliente", self.open_offer, symbol="file-description", role="primary")
        summary.addWidget(self.save_button)
        summary.addWidget(self.offer_button)
        self.price_layouts = (total_layout, summary)
        body.addWidget(self.summary_panel)
        self._product_options()
        self._draw_lines()

    def _catalog_page(self):
        page, header = self._page("catalog", "Productos y tarifas", "")
        self.catalog_status = self.catalog_hint
        self.catalog_button = button("Abrir Excel de tarifas", self.open_catalog, symbol="folder", role="primary")
        for control in (
            button("Elegir otro Excel…", self.choose_catalog, symbol="file-spreadsheet"),
            button("Actualizar tarifas", self.reload_catalog, symbol="refresh"),
            self.catalog_button,
        ):
            header.addWidget(control)
        panel = card()
        panel_layout = self.catalog_content = vbox(panel, 20, 14)
        filters = hbox(spacing=12)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar producto…")
        self.search.setAccessibleName("Buscar producto")
        clearable(self.search)
        self.search.setProperty("role", "search")
        self.search.addAction(icon("search", "muted", 16), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setMinimumWidth(210)
        self.category = Select()
        self.category.setAccessibleName("Filtrar categoría")
        self.category.setMinimumWidth(214)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.category)
        panel_layout.addLayout(filters)
        self.product_table = DataTable([
            ("Código", 88), ("Producto", 220), ("Categoría", 138), ("Unidad", 100),
            ("Coste fijo", 100), ("Coste/unidad", 112), ("Activo", 78), ("", 44),
        ], stretch=1, status=6, strong=1)
        self.product_table.set_empty("search", "Ningún producto coincide. Cambia la búsqueda o la categoría.")
        self.product_table.setSelectionMode(DataTable.SelectionMode.NoSelection)
        panel_layout.addWidget(self.product_table, 1)
        note = hbox(spacing=8)
        image = label()
        image.setPixmap(icon("info-circle", "blue600", 16).pixmap(16, 16))
        note.addWidget(image)
        note.addWidget(label("Guarda los cambios en Excel y pulsa Actualizar tarifas. Se conservan los precios ya presupuestados.", "muted", wrap=True), 1)
        panel_layout.addLayout(note)
        page.addWidget(panel, 1)
        self._refresh_catalog_view()

    def _history_page(self):
        self.history_contact = None
        page, header = self._page("history", "Presupuestos guardados", "Busca un trabajo anterior para abrirlo o preparar una copia.")
        header.addWidget(button("Nuevo presupuesto", self.clear_budget, symbol="plus"))
        panel = card()
        content = self.history_content = vbox(panel, 20, 14)
        filters = hbox(spacing=12)
        self.history_search = QLineEdit()
        self.history_search.setAccessibleName("Buscar por cliente, trabajo, fecha o número de presupuesto")
        self.history_search.setPlaceholderText("Cliente, trabajo, fecha o número…")
        clearable(self.history_search)
        self.history_search.setProperty("role", "search")
        self.history_search.addAction(icon("search", "muted", 16), QLineEdit.ActionPosition.LeadingPosition)
        self.history_search.textChanged.connect(self._filter_history)
        self.history_search.returnPressed.connect(self.load_record)
        filters.addWidget(self.history_search, 1)
        self.all_history = button("Ver todos", self.reset_history, role="small")
        self.all_history.hide()
        filters.addWidget(self.all_history)
        self.history_count = label("", "field")
        filters.addWidget(self.history_count)
        content.addLayout(filters)
        self.history_table = DataTable([("Fecha", 106), ("Cliente", 222), ("Trabajo", 210),
                                        ("Precio sin IVA", 126), ("Presupuesto", 198)], stretch=2, strong=1)
        self.history_table.setAccessibleName("Presupuestos guardados")
        self.history_table.doubleClicked.connect(lambda _index: self.load_record())
        self.history_table.itemSelectionChanged.connect(self._history_actions)
        content.addWidget(self.history_table, 1)
        self.history_empty = self.history_table.set_empty("folder")
        bar = hbox(spacing=10)
        self.open_budget_button = button("Abrir", self.load_record, symbol="folder", role="primary")
        self.copy_budget_button = button("Hacer copia", lambda: self.load_record(as_copy=True), symbol="copy")
        self.history_offer_button = button("Ver PDF del cliente", lambda: self.open_offer(self._history_selected()), symbol="file-description")
        self.history_preview_button = button("Costes internos", self._history_summary, symbol="eye")
        self.history_preview_button.setToolTip("Solo para la empresa. Incluye costes y beneficio.")
        for action in (self.open_budget_button, self.copy_budget_button, self.history_offer_button, self.history_preview_button):
            bar.addWidget(action)
        bar.addStretch()
        content.addLayout(bar)
        page.addWidget(panel, 1)
        self.history_note = label("", "expenseStrong", wrap=True)
        self.history_note.hide()
        page.addWidget(self.history_note)

    def _connect_inputs(self):
        self._typed_details = False
        for field in (self.customer.lineEdit(), self.title):
            field.textEdited.connect(lambda: setattr(self, "_typed_details", True))
        self.customer.lineEdit().editingFinished.connect(self._complete_customer)
        self.customer.activated.connect(lambda: self.title.setFocus())
        self.quantity.textChanged.connect(self._product_hint)
        self.quantity.textChanged.connect(self._update_summary)
        for control in (self.customer, self.title, self.benefit_percent):
            control.textChanged.connect(self._mark_dirty)
        self.benefit_mode.currentTextChanged.connect(self._mark_dirty)
        self.product_combo.currentTextChanged.connect(self._product_hint)
        self.product_combo.currentTextChanged.connect(self._update_summary)
        self.product_combo.activated.connect(lambda: self.quantity.setFocus())
        self.product_combo.lineEdit().returnPressed.connect(self._confirm_service)
        self.search.textChanged.connect(self._filter_products)
        self.category.currentTextChanged.connect(self._filter_products)

    def _fit_page(self):
        page = self.pages.currentWidget()
        if page:
            # Al redimensionar, mide la hoja tras ocultar columnas y controles secundarios.
            page.layout().activate()
            hint = page.minimumSizeHint()
            self.surface.setMinimumSize(max(640, hint.width()), max(375, hint.height()))

    def _fit_budget(self):
        short = self.height() < 605
        tiny = self.height() < 535
        low = self.height() < 690
        narrow = self.width() < 1120
        self.budget_hint.setVisible(self.height() >= 720 and not narrow)
        page, left, details, add, services = self.budget_layouts
        # Aire vertical: borde de la página, relleno del panel, entre bloques y dentro de cada bloque.
        edge, v, block, close = ((4, 4, 6, 4) if self.height() < 445 else (8, 8, 6, 4) if tiny else (8, 10, 8, 5) if short
                                 else (18, 18, 14, 8) if low else (18, 22, 20, 10) if self.height() < 820 else (24, 28, 28, 14))
        side, inner = (12, 14) if narrow else (28, 24) if self.width() >= 1400 else (24, 22)
        page.setContentsMargins(side, edge, side, edge)
        page.setSpacing(4 if tiny else 6 if short else 14 if low else 16)
        left.setContentsMargins(inner, v, inner, v)
        left.setSpacing(block)
        for group in (details, add, services):
            group.setSpacing(close)
        for group in self.field_groups:
            group.setSpacing(3 if tiny else 4 if short else 6)
        self.budget_body.setSpacing(12 if narrow else 20)
        self.costs_layout.setSpacing(2 if short else 4 if low else 8)
        self.service_count.setVisible(self.height() >= 700)
        self.line_table.setMinimumHeight(80 if short else 104)
        self.line_table.horizontalHeader().setFixedHeight(27 if tiny else 34)
        self.line_table.verticalHeader().setDefaultSectionSize(31 if tiny else 40)
        header, summary = self.price_layouts
        header.setContentsMargins(inner-1, 7 if tiny else 10 if short else 14 if low else 20, inner-1, 6 if tiny else 10 if short else 14 if low else 20)
        summary.setContentsMargins(inner-1, 6 if tiny else 9 if short else 14 if low else 20, inner-1, v)
        summary.setSpacing(3 if tiny else 5 if short else 9 if low else 16)
        self.gain_panel.layout().setContentsMargins(*((10, 2, 10, 2) if short else (12, 7, 12, 8) if low else (14, 11, 14, 12)))
        # Con la escala de Windows ampliada los campos editables solo muestran el principio.
        job = [text.strip() for text in (self.customer.text(), self.title.text()) if text.strip()]
        self.compact_job.setVisible(narrow and bool(job))
        if narrow and job:
            width = self.summary_panel.width() - 2 * inner - 4
            metrics = self.compact_job.fontMetrics()
            self.compact_job.setText("\n".join(metrics.elidedText(text, Qt.TextElideMode.ElideRight, width) for text in job))
            self.compact_job.setToolTip("\n".join(job))
        for control in self.cost_details:
            control.setVisible(not tiny)
        self.benefit_caption.setVisible(not tiny and not (narrow and low))
        self.preset_bar.setVisible(not short)
        self._fit_total()

    def _fit_total(self):
        """Los importes largos reducen su letra antes que cortarse o pisar su etiqueta."""
        def fit(metric, width, size, floor):
            font = QFont(metric.font())
            while size > floor:
                font.setPixelSize(size)
                if QFontMetrics(font).horizontalAdvance(metric.text()) <= width:
                    break
                size -= 1
            style = f"font-size:{size}px;"
            if style != metric.styleSheet():
                metric.setStyleSheet(style)
            return size

        panel = self.summary_panel.width()
        fit(self.metrics["total"], panel - (42 if self.width() < 1120 else 50), TYPE["total"][1] if self.height() >= 605 else 32, 16)
        inside = panel - 2 * (13 if self.width() < 1120 else 21) - 36
        for caption in ("Beneficio previsto", "Beneficio"):
            self.gain_caption.setText(caption)
            if fit(self.metrics["benefit"], inside - self.gain_caption.sizeHint().width(), TYPE["heading"][1], 14) >= 17:
                break

    def navigate(self, page):
        if page == "history" and self.history_contact:
            self.reset_history()
        if page == "invoices" and (self.invoices_page.contact_filter or self.invoices_page.as_of):
            self.invoices_page.reset_filters()
        self.show_page(page)
        if page in ("contacts", "history"):
            self._focus_search()

    def show_page(self, page):
        if page in ("expenses", "dashboard"):
            self.dashboard_page.tabs.setCurrentIndex(1 if page == "expenses" else 0)
        self._active_navigation(page)
        self.current_page = "dashboard" if page == "expenses" else page
        self.pages.setCurrentWidget(self.views[self.current_page])
        self.content_scroll.horizontalScrollBar().setValue(0)
        self.content_scroll.verticalScrollBar().setValue(0)
        if page == "history":
            self._refresh_history()
        if page == "budget":
            self.customer.refresh()
        if self.current_page in ("invoices", "dashboard", "contacts"):
            self.views[self.current_page].refresh()
        self._update_summary()
        self._fit_page()

    def _product_options(self):
        selected = self.product_combo.currentData()
        self.product_combo.blockSignals(True)
        self.product_combo.clear()
        for product in self.products:
            if product.active:
                self.product_combo.addItem(f"{product.name} · {product.code}", product.code)
                self.product_combo.setItemData(self.product_combo.count()-1, search_key(f"{product.name} {product.code}"),
                                               Qt.ItemDataRole.UserRole + 1)
        index = self.product_combo.findData(selected)
        removed = selected and index < 0 and self.quantity.text().strip()
        self.product_combo.setCurrentIndex(-1 if removed else max(0, index))
        self.product_combo.blockSignals(False)
        self._product_hint()
        if removed:
            self.product_hint.setText("La tarifa ya no incluye el servicio elegido. Selecciona otro o borra la cantidad.")
        self._show_price_changes()

    def _selected_product(self):
        text = self.product_combo.currentText().strip().casefold()
        if not text:
            return None
        found = [product for product in self.products if product.active and text in
                 (product.code.casefold(), product.name.casefold(), f"{product.name} · {product.code}".casefold())]
        return found[0] if len(found) == 1 else None

    def _focus_service(self):
        self.product_combo.setFocus()
        edit = self.product_combo.lineEdit()
        edit.setSelection(len(edit.text()), -len(edit.text()))

    def _service_at_start(self):
        self.product_combo.lineEdit().setCursorPosition(0)

    def _confirm_service(self):
        if self._selected_product():
            self.quantity.setFocus()
            self.quantity.selectAll()

    def _repeat_quantity(self):
        if self.lines:
            self.quantity.setText(str(self.lines[-1].quantity))
            self.quantity.setFocus()
            self.quantity.selectAll()

    def _product_hint(self, *_):
        set_tone(self.product_hint)
        product = self._selected_product()
        self.add_button.setEnabled(product is not None)
        self.repeat_button.hide()
        self.add_button.setText("Añadir")
        if not product:
            self.product_combo.setToolTip("Escribe parte del nombre o el código y elige un servicio.")
            self.product_hint.setText("Elige un servicio de la lista o escribe su código completo.")
            return
        price = f"{format_money(product.fixed_cost)} de preparación + {format_number(product.unit_cost, 4)} € por {product.unit}"
        if self.width() < 1080:
            price = f"{product.name} · {format_money(product.fixed_cost)} + {format_number(product.unit_cost, 4)} €/{product.unit}"
        same = next((line for line in self.lines if line.product.code.casefold() == product.code.casefold()), None)
        if same and self.quantity.text().strip():
            self.add_button.setText("Sumar")
            try:
                amount = parse_quantity(self.quantity.text())
                price = f"Ya hay {same.quantity:,}. Al sumar quedarán {same.quantity+amount:,}.".replace(",", ".")
            except ValueError as exc:
                price = str(exc)
        elif self.lines and not same and not self.quantity.text().strip():
            self.repeat_button.setText(f"Usar {self.lines[-1].quantity:,}".replace(",", "."))
            self.repeat_button.setToolTip("Copiar la cantidad del último servicio. Pulsa Añadir para confirmarla.")
            self.repeat_button.show()
        self.product_hint.setText(price)
        self.product_combo.setToolTip(f"{product.name} · {product.code}\n{product.notes}")

    def _complete_customer(self):
        if not self._loading and not self.saved_record:
            self.customer.choose_exact_match()

    def budget_contact(self):
        if self.customer.match_warning():
            self.navigate("contacts")
            self.contacts_page.active_filter.setCurrentIndex(0)
            self.contacts_page.search.setText(self.customer.text())
            return
        contact = self.customer.selected_contact()
        dialog = ContactDialog(self.business, self, contact or {"name": self.customer.text().strip()}, quick=not contact)
        if dialog.exec():
            selected = dialog.result_contact
            self.customer.refresh()
            self.customer.setCurrentIndex(self.customer.findData(selected["id"]))
            if self.saved_record and self.saved_record.get("contact_id") != selected["id"]:
                self._mark_dirty()
            else:
                self._update_summary()
            self.title.setFocus()
        dialog.deleteLater()

    def budget_for(self, contact):
        if not contact["active"] or not self.clear_budget():
            return
        self.customer.setCurrentIndex(self.customer.findData(contact["id"]))
        self.title.setFocus()

    def _draw_lines(self, selected=None):
        rows = [(line.product.name, f"{line.quantity:,}".replace(",", "."),
                 format_money(line.product.fixed_cost), f"{format_number(line.product.unit_cost, 4)} €",
                 format_money(line_cost(line))) for line in self.lines]
        self.line_table.fill(rows, [line.product.code for line in self.lines], numeric=(1, 2, 3, 4))
        if rows:
            self.line_table.selectRow(min(selected if selected is not None else len(rows)-1, len(rows)-1))
            self.line_table.scrollToItem(self.line_table.currentItem())
        self._line_selection()
        self.undo_button.setVisible(self._previous_lines is not None)
        self._product_hint()
        self._show_price_changes()
        self.service_count.setText(f"Servicios añadidos ({len(rows)})" if rows else "Servicios del presupuesto")

    def _show_price_changes(self):
        catalog = {p.code.casefold(): p for p in self.products if p.active}
        self.price_changes = {}
        for i, line in enumerate(self.lines):
            old = line.product
            new = catalog.get(old.code.casefold())
            if not new or (old.name, old.unit, old.fixed_cost, old.unit_cost) != (
                    new.name, new.unit, new.fixed_cost, new.unit_cost):
                self.price_changes[i] = new
        self.review_prices_button.setVisible(bool(self.price_changes))
        self.fixed_note.setVisible(self.width() >= 1170 and not self.price_changes and bool(self.lines))

    def review_prices(self):
        if not self.price_changes:
            return
        if not self.result or self.quantity.text().strip():
            QMessageBox.information(self, "Revisar tarifas", "Termina de añadir los servicios y revisa el beneficio antes de comparar.")
            return
        updated, details = list(self.lines), []
        try:
            for i, product in self.price_changes.items():
                line = self.lines[i]
                if not product or (product.name, product.unit) != (line.product.name, line.product.unit):
                    QMessageBox.information(self, "Revisar tarifas",
                        f"«{line.product.name}» ha cambiado o ya no está disponible. "
                        "Comprueba su nombre y unidad en Tarifas. Se conservan todos los precios del presupuesto.")
                    return
                updated[i] = BudgetLine(product, line.quantity)
                details.append(f"{product.name} · Coste de {format_money(line_cost(line))} a {format_money(line_cost(updated[i]))}")
            total = calculate_budget(updated, self._percent(),
                                     MODES[self.benefit_mode.currentText()]).final_price
        except (ValueError, ArithmeticError):
            QMessageBox.warning(self, "Revisar tarifas", "Revisa las cantidades y los precios del Excel.")
            return
        question = QMessageBox(self)
        question.setWindowTitle("Comparar tarifas")
        question.setText("Hay tarifas distintas en el Excel.\n\n"
                         f"Precio de este presupuesto sin IVA    {format_money(self.result.final_price)}\n"
                         f"Precio sin IVA con las tarifas actuales    {format_money(total)}")
        question.setInformativeText("Si aplicas el cambio, podrás deshacerlo. Al guardar se creará un presupuesto nuevo.")
        question.setDetailedText("\n".join(details))
        apply = question.addButton("Aplicar tarifas actuales", QMessageBox.ButtonRole.AcceptRole)
        keep = question.addButton("Conservar precios", QMessageBox.ButtonRole.RejectRole)
        question.setDefaultButton(keep)
        question.setEscapeButton(keep)
        question.exec()
        if question.clickedButton() is apply:
            self._change_lines(updated, next(iter(self.price_changes)))
            self._sample_prices = self.using_sample

    def _line_selection(self):
        selected = self.line_table.selected_id() is not None
        self.edit_line_button.setEnabled(selected)
        self.remove_line_button.setEnabled(selected)

    def _change_lines(self, lines, index, *, adding_sample=False):
        if lines:
            try:
                calculate_budget(lines, Decimal(0))
            except ArithmeticError as exc:
                raise ValueError("El coste es demasiado grande. Revisa la tarifa y la cantidad.") from exc
        self._previous_lines, self.lines = (self.lines, self._sample_prices), lines
        self._sample_prices = bool(lines) and (self._sample_prices or adding_sample)
        self._draw_lines(index)
        self._mark_dirty()

    def undo_line(self):
        if self._previous_lines is not None:
            (self.lines, self._sample_prices), self._previous_lines = self._previous_lines, None
            self._draw_lines()
            self._mark_dirty()

    def add_line(self):
        try:
            product = self._selected_product()
            if product is None:
                self._focus_service()
                return
            quantity = parse_quantity(self.quantity.text())
            index = self.product_combo.findData(product.code)
            self.product_combo.setCurrentIndex(index)
            self.product_combo.setEditText(self.product_combo.itemText(index))
            lines = list(self.lines)
            for index, line in enumerate(lines):
                if line.product.code.casefold() == product.code.casefold():
                    if line.product.fixed_cost != product.fixed_cost or line.product.unit_cost != product.unit_cost:
                        raise ValueError("Este servicio ya usa otra tarifa. Conserva esa línea o quítala para usar el precio actualizado.")
                    lines[index] = BudgetLine(line.product, line.quantity + quantity)
                    break
            else:
                index = len(lines)
                lines.append(BudgetLine(product, quantity))
            self._change_lines(lines, index, adding_sample=self.using_sample)
            self.quantity.clear()
            self._focus_service()
        except (ValueError, ArithmeticError) as exc:
            self.product_hint.setText(str(exc) if self.quantity.text() else "Escribe cuántas unidades necesitas. Por ejemplo, 500.")
            set_tone(self.product_hint, "bad")
            self.quantity.setFocus()
            self.quantity.selectAll()

    def edit_quantity(self):
        if not self.line_table.selected_id():
            return
        index = self.line_table.currentRow()
        line = self.lines[index]
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar cantidad")
        dialog.setMinimumWidth(420)
        layout = vbox(dialog, 20, 10)
        layout.addWidget(label(line.product.name, "section", wrap=True))
        current = f"{line.quantity:,}".replace(",", ".")
        layout.addWidget(label(f"Cantidad actual     {current}", "costStrong"))
        layout.addWidget(label("Nueva cantidad total", "field"))
        value = QLineEdit()
        value.setAccessibleName("Nueva cantidad total")
        layout.addWidget(value)
        hint = label("", "muted", wrap=True)
        layout.addWidget(hint)
        actions = hbox(spacing=10)
        actions.addStretch()
        cancel = button("Cancelar", dialog.reject)
        cancel.setAutoDefault(False)
        actions.addWidget(cancel)
        apply = button("Cambiar cantidad", role="primary")
        apply.setDefault(True)
        actions.addWidget(apply)
        layout.addLayout(actions)

        def validate(text):
            try:
                qty = parse_quantity(text) if text.strip() else None
                if qty is None:
                    hint.setText("La cifra nueva sustituirá a la anterior.")
                elif qty == line.quantity:
                    hint.setText(f"La cantidad ya es {current}.")
                else:
                    hint.setText(f"La cantidad pasará de {current} a {qty:,}.".replace(",", "."))
                set_tone(hint)
                apply.setEnabled(qty is not None and qty != line.quantity)
            except ValueError as exc:
                hint.setText(str(exc))
                set_tone(hint, "bad")
                apply.setEnabled(False)

        def change():
            try:
                lines = list(self.lines)
                lines[index] = BudgetLine(line.product, parse_quantity(value.text()))
                self._change_lines(lines, index)
                dialog.accept()
            except ValueError as exc:
                hint.setText(str(exc))
                set_tone(hint, "bad")
                value.setFocus()
                value.selectAll()

        apply.clicked.connect(change)
        value.textChanged.connect(validate)
        validate("")
        value.setFocus()
        dialog.exec()
        dialog.deleteLater()

    def remove_line(self):
        if self.line_table.selected_id():
            index = self.line_table.currentRow()
            self._change_lines(self.lines[:index] + self.lines[index+1:], index)

    def _mark_dirty(self, *_):
        if not self._loading:
            if self.saved_record:
                self.source_id = self.saved_record["id"]
            self.saved_record = None
            self._update_summary()

    def _save_shortcut(self):
        if self.current_page == "budget" and self.save_button.isEnabled():
            self.save_budget()

    def _choose_benefit(self, value):
        self.benefit_percent.setText(str(value))
        self.presets[value].setChecked(True)

    def _percent(self):
        value = self.benefit_percent.text().strip().removesuffix("%")
        return parse_decimal(value, field_name="el porcentaje de beneficio")

    def _update_summary(self, *_):
        pending = bool(self.quantity.text().strip())
        saved = None if pending else self.saved_record
        copying = self.source_id or (self.saved_record and pending)
        self.budget_title.setText("Presupuesto guardado" if saved else "Copia sin guardar" if copying
                                  else "Nuevo presupuesto")
        self.budget_hint.setText("Puedes abrir el PDF del cliente. Si haces cambios, guardarás una copia." if saved
                                 else "El presupuesto original se conserva." if copying
                                 else "Empieza por el cliente y añade los servicios del trabajo.")
        warning = self.customer.match_warning()
        linked = self.customer.matches_contact()
        self.contact_button.setText("Ver en Clientes" if warning else "Ver ficha" if linked
                                    else "Crear ficha" if self.customer.text().strip() else "Nuevo cliente")
        self.contact_button.setToolTip("Guarda el cliente en la agenda para futuros trabajos." if not linked else "Consultar o editar la ficha.")
        margin = self.benefit_mode.currentText() == "Margen sobre venta"
        percent = None
        self.metrics["markup"].setVisible(margin)
        self.metrics["margin"].setVisible(not margin)
        tone = ""
        try:
            percent = self._percent()
            self.result = calculate_budget(self.lines, percent, MODES[self.benefit_mode.currentText()])
            for key, attr in (("fixed", "fixed_total"), ("variable", "variable_total"), ("base", "base_cost"),
                              ("benefit", "benefit_amount"), ("total", "final_price")):
                self.metrics[key].setText(format_money(getattr(self.result, attr)))
            self.metrics["markup"].setText(f"Equivale a sumar un {format_number(self.result.markup_percent)} % al coste.")
            self.metrics["margin"].setText(f"Margen sobre la venta del {format_number(self.result.margin_percent)} %.")
            if saved:
                self.status.setText(f"Guardado · {saved['id']}")
                tone = "ok"
            elif not self.customer.text().strip():
                self.status.setText("Escribe o elige un cliente para guardar.")
            elif self.source_id:
                self.status.setText("El original se conserva en Guardados.")
            elif not linked:
                self.status.setText("Cliente sin ficha. Puedes guardarlo en Clientes con «Crear ficha».")
            else:
                self.status.setText("Guarda para ver el PDF del cliente.")
        except (ValueError, ArithmeticError, KeyError) as exc:
            self.result = None
            for key, metric in self.metrics.items():
                metric.setText("—" if key not in ("markup","margin") else "")
            message = str(exc) if isinstance(exc, ValueError) else "Revisa las tarifas, las unidades y el porcentaje."
            self.status.setText(message if self.lines else "Añade un servicio para ver el total.")
            if self.lines:
                tone = "bad"
        for value, preset in self.presets.items():
            preset.setEnabled(not margin or value < 100)
            preset.setChecked(percent == value)
        if warning and not saved:
            self.status.setText(warning)
            tone = "bad"
        elif pending:
            self.status.setText(f"Pulsa {self.add_button.text()} o borra la cantidad." if self._selected_product()
                                else "Selecciona un servicio para añadir la cantidad.")
        set_tone(self.status, tone)
        self.steps[1].set_done(bool(self.customer.text().strip()) and not (warning and not saved))
        self.steps[2].set_done(bool(self.lines) and not pending)
        self.steps[3].set_done(bool(saved))
        self.price_header.stamp(bool(saved))
        enabled = not pending and self.result is not None and bool(self.customer.text().strip()) and not warning
        self.save_button.setText("Guardar copia" if copying else "Guardar presupuesto")
        self.save_button.setEnabled(enabled and not saved)
        self.save_button.setVisible(not saved)
        self.saved_tools.setVisible(bool(saved))
        self.example_button.setVisible(not saved)
        for action in (self.offer_button, self.preview_button, self.invoice_button):
            action.setVisible(bool(saved))
            action.setEnabled(bool(saved))
        self.start_button.setEnabled(bool(self.lines or self.customer.text() or self.title.text() or self.quantity.text()))
        if hasattr(self, "current_page") and self.current_page == "budget":
            self._fit_budget()
            self._fit_page()
            QTimer.singleShot(0, self._fit_page)

    def _confirm_discard(self):
        if not self.quantity.text().strip() and (self.saved_record is not None or not (
                self.lines or self._typed_details and (self.customer.text().strip() or self.title.text().strip()))):
            return True
        question = QMessageBox(self)
        question.setWindowTitle("Presupuesto sin guardar")
        question.setText("Hay una cantidad escrita sin añadir. Vuelve al presupuesto para incluirla."
                         if self.quantity.text().strip() else "Hay cambios sin guardar. ¿Qué quieres hacer?")
        save = question.addButton(self.save_button.text(), QMessageBox.ButtonRole.AcceptRole) if self.save_button.isEnabled() else None
        discard = question.addButton("Descartar cambios", QMessageBox.ButtonRole.DestructiveRole)
        cancel = question.addButton("Seguir editando", QMessageBox.ButtonRole.RejectRole)
        question.setDefaultButton(cancel)
        question.setEscapeButton(cancel)
        question.exec()
        if save and question.clickedButton() is save:
            self.save_budget()
            return self.saved_record is not None
        return question.clickedButton() is discard

    def clear_budget(self):
        if not self._confirm_discard():
            return False
        self._loading = True
        self.lines, self.saved_record, self._previous_lines = [], None, None
        self.source_id = None
        self._sample_prices = False
        self._typed_details = False
        self.customer.clear()
        self.title.clear()
        self.quantity.clear()
        self.product_combo.setCurrentIndex(0)
        self.product_combo.setEditText(self.product_combo.itemText(0))
        self._product_hint()
        self.benefit_percent.setText("25")
        self.benefit_mode.setCurrentText("Sobre el coste")
        self._loading = False
        self._draw_lines()
        self.show_page("budget")
        self._focus_search()
        return True

    def load_example(self):
        if not self._confirm_discard():
            return
        product = self.example_product
        if product is None:
            QMessageBox.information(self, "Ejemplo", "Este ejemplo utiliza EN001 del catálogo sintético. Puedes crear otro presupuesto con los servicios de tu Excel.")
            return
        self._loading = True
        self._previous_lines = None
        self._sample_prices = True
        self.source_id = None
        self.quantity.clear()
        position = self.product_combo.findData(product.code)
        if position >= 0:
            self.product_combo.setCurrentIndex(position)
            self.product_combo.setEditText(self.product_combo.itemText(position))
        self.lines, self.saved_record = [BudgetLine(product, 4000)], None
        self.customer.setText("Cliente de demostración")
        self.title.setText("Encuadernación de 4.000 libros")
        self.title.setCursorPosition(0)
        self.benefit_percent.setText("25")
        self.benefit_mode.setCurrentText("Sobre el coste")
        self._loading = False
        self._draw_lines()
        self.show_page("budget")

    def save_budget(self):
        if not self.save_button.isEnabled() or self.saved_record:
            return
        try:
            self._complete_customer()
            contact = self.customer.selected_contact()
            if contact and (not contact["active"] or contact["name"] != self.customer.text()):
                self.customer.refresh()
                self._update_summary()
                raise ValueError("Ha cambiado la ficha del cliente. Comprueba el nombre y el estado antes de guardar.")
            self.saved_record = self.store.save(
                customer=self.customer.text(), title=self.title.text(), lines=self.lines,
                benefit_percent=self._percent(), mode=MODES[self.benefit_mode.currentText()],
                contact_id=(contact or {}).get("id"), synthetic=self._sample_prices)
            self._previous_lines = None
            self.source_id = None
            self.undo_button.hide()
            self.history_contact = None
            self.history_search.clear()
            self._update_summary()
            self.customer.show_name()
            self.title.setCursorPosition(0)
            self._service_at_start()
            self.offer_button.setFocus(Qt.FocusReason.OtherFocusReason)
        except (OSError, ValueError, ArithmeticError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "No se pudo guardar", str(exc))

    def open_offer(self, record=None):
        record = record or self.saved_record
        if not record:
            return
        try:
            from .documents import export_offer
            path = export_offer(record, self.project_root, self.storage_dir / "ofertas")
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "No se pudo preparar el PDF", str(exc))
            return
        try:
            from .offer_ui import OfferDialog
            preview = OfferDialog(self, path, format_money(Decimal(record["totals"]["final_price"])))
            preview.exec()
            preview.deleteLater()
        except (ImportError, OSError, RuntimeError):
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):
                QMessageBox.information(self, "PDF guardado", f"El PDF se ha guardado aquí:\n{path}")

    def open_summary(self, record=None):
        record = record or self.saved_record
        if record:
            try:
                path = export_budget(record, self.project_root, self.storage_dir / "resumenes")
                webbrowser.open(path.resolve().as_uri())
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Resumen", str(exc))

    def open_invoice(self):
        if self.saved_record is None:
            return
        try:
            config = company_config(self.project_root)
            draft = self.invoice_store.load_draft(self.saved_record["id"])
            invoice = draft or invoice_from_budget(
                self.saved_record, config, self.invoice_store.suggested_number(config))
            contact = self.business.contact(self.saved_record.get("contact_id"))
            if contact and not draft:
                invoice.update(contact_id=contact["id"], customer={key: contact[key] for key in ("name", "address", "nif", "code")},
                    due_date=(date.fromisoformat(invoice["date"])+timedelta(days=contact["payment_days"])).isoformat(),
                    payment_method=f"{contact['payment_method']} · {contact['payment_days']} días")
            editor = InvoiceDialog(invoice, self.invoice_store, self)
            editor.exec()
            if editor.final_path:
                self.status.setText(f"Factura guardada: {editor.invoice['number']} · Consulta el PDF y sus cobros en Facturas.")
            self.customer.refresh()
            editor.deleteLater()
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Factura", str(exc))

    def open_invoices(self):
        self.show_page("invoices")

    def _refresh_catalog_view(self):
        category = self.category.currentText()
        self.category.blockSignals(True)
        self.category.clear()
        for text in ["Todas las categorías"] + sorted({product.category for product in self.products}):
            self.category.addItem(text)
        index = self.category.findText(category)
        self.category.setCurrentIndex(max(0, index))
        self.category.blockSignals(False)
        bundled = self.catalog_path.resolve() == self.sample_catalog.resolve()
        self.catalog_button.setText("Crear mi Excel…" if bundled else "Abrir Excel de tarifas")
        self.catalog_status.setText(f"{len(self.products)} productos · {self.catalog_path.name}" +
                                    (" · Precios de ejemplo. Revísalos antes de presupuestar." if self.using_sample else ""))
        self._filter_products()

    def _filter_products(self, *_):
        query, category = search_key(self.search.text()), self.category.currentText()
        shown = [p for p in self.products if query in search_key(f"{p.code} {p.name} {p.category}")
                 and (category == "Todas las categorías" or p.category == category)]
        self.product_table.fill(
            [(p.code, p.name, p.category, p.unit, format_money(p.fixed_cost),
              f"{format_number(p.unit_cost, 4)} €", "Sí" if p.active else "No", "") for p in shown],
            [p.code for p in shown], numeric=(4, 5))
        for row, product in enumerate(shown):
            options = button("", lambda _checked=False, p=product: self._product_details(p), symbol="dots", role="dots", size=16)
            options.setAccessibleName(f"Detalles de {product.name}")
            options.setToolTip("Ver detalles")
            holder = QWidget()
            hbox(holder).addWidget(options)
            self.product_table.setCellWidget(row, 7, holder)

    def _product_details(self, product):
        QMessageBox.information(self, product.name,
            f"{product.code} · {product.category}\nUnidad: {product.unit}\n"
            f"Coste fijo: {format_money(product.fixed_cost)}\nCoste por unidad: {format_number(product.unit_cost, 4)} €\n\n{product.notes}")

    def open_catalog(self):
        try:
            if self.catalog_path.resolve() == self.sample_catalog.resolve():
                destination, _ = QFileDialog.getSaveFileName(
                    self, "Guardar una copia para preparar tus tarifas", "Tarifas BJC.xlsx", "Excel (*.xlsx)")
                if not destination:
                    return
                path = Path(destination)
                if path.exists():
                    QMessageBox.information(self, "Tarifas", "Usa un nombre nuevo para conservar el archivo que ya existe.")
                    return
                with path.open("xb") as file:
                    file.write(self.sample_catalog.read_bytes())
                write_json(self.storage_dir / "preferencias.json", {"catalog_path": str(path.resolve())})
                self.catalog_path = path
                self._refresh_catalog_view()
            os.startfile(str(self.catalog_path))
        except OSError as exc:
            QMessageBox.warning(self, "Excel", f"No se pudo abrir el catálogo: {exc}")

    def reload_catalog(self):
        try:
            self.products = load_catalog(self.catalog_path)
            self._show_data_status()
            self._product_options()
            self._refresh_catalog_view()
            self.show_page("catalog")
            if not self.using_sample:
                self.catalog_status.setText(f"{len(self.products)} productos actualizados. Se conservan los precios ya presupuestados.")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "No se actualizaron las tarifas", str(exc))

    def choose_catalog(self):
        value, _filter = QFileDialog.getOpenFileName(self, "Seleccionar catálogo de productos", str(self.catalog_path.parent), "Excel (*.xlsx)")
        if value:
            try:
                path = Path(value)
                products = load_catalog(path)
                write_json(self.storage_dir / "preferencias.json", {"catalog_path": str(path)})
                self.catalog_path, self.products = path, products
                self._show_data_status()
                self._product_options()
                self._refresh_catalog_view()
                self.show_page("catalog")
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Catálogo", str(exc))

    def _refresh_history(self):
        self.records, errors = self.store.list_records()
        self.history_note.setText(f"Archivos que no se han podido leer · {len(errors)}. Se conservan en este equipo.")
        self.history_note.setVisible(bool(errors))
        self._filter_history()

    def reset_history(self):
        self.history_contact = None
        self.history_search.clear()
        self._filter_history()

    def _filter_history(self, *_):
        query = search_key(self.history_search.text())
        self.all_history.setVisible(bool(self.history_contact))
        rows, identifiers = [], []
        for record in self.records:
            if self.history_contact and record.get("contact_id") != self.history_contact["id"]:
                continue
            day = date.fromisoformat(record["created_at"][:10]).strftime("%d/%m/%Y")
            if query not in search_key(f"{record['customer']} {record['title']} {record['id']} {day}"):
                continue
            rows.append((day, record["customer"], record["title"], format_money(Decimal(record["totals"]["final_price"])), record["id"]))
            identifiers.append(record["id"])
        self.history_table.fill(rows, identifiers, numeric=(3,))
        linked = "1 vinculado" if len(rows) == 1 else f"{len(rows)} vinculados"
        self.history_count.setText(linked if self.history_contact else f"{len(rows)} de {len(self.records)}")
        if self.history_contact:
            self.history_search.setPlaceholderText(f"Trabajos de {self.history_contact['name']}")
        else:
            self.history_search.setPlaceholderText("Cliente, trabajo, fecha o número…")
        self.history_empty.setText("Sin resultados. Prueba con otro cliente o trabajo." if self.records else
                                   "Aún no has guardado presupuestos. Pulsa Nuevo presupuesto para empezar.")
        if self.history_contact and not rows:
            self.history_empty.setText("No hay presupuestos vinculados a esta ficha con esa búsqueda.")
        if rows:
            self.history_table.selectRow(0)
        self._history_actions()

    def _history_actions(self):
        for action in (self.open_budget_button, self.copy_budget_button, self.history_offer_button, self.history_preview_button):
            action.setEnabled(bool(self.history_table.selected_id()))

    def _history_selected(self):
        selected = self.history_table.selected_id()
        return next((record for record in self.records if record["id"] == selected), None)

    def load_record(self, _checked=False, *, as_copy=False):
        record = self._history_selected()
        if record and self._confirm_discard():
            self._loading = True
            self._previous_lines = None
            self.quantity.clear()
            self.lines = lines_from_record(record)
            self._sample_prices = record.get("synthetic", True)
            self.customer.refresh()
            self.customer.setText(record["customer"])
            contact = self.business.contact(record.get("contact_id"))
            if contact and contact["name"] == record["customer"]:
                index = self.customer.findData(contact["id"])
                if index >= 0:
                    self.customer.setCurrentIndex(index)
            self.title.setText(record["title"])
            self.title.setCursorPosition(0)
            self.benefit_percent.setText(record["benefit_percent"])
            self.benefit_mode.setCurrentText(next(key for key, value in MODES.items() if value == record["benefit_mode"]))
            self.saved_record = None if as_copy else record
            self.source_id = record["id"] if as_copy else None
            self._loading = False
            self._draw_lines()
            self.show_page("budget")
            if as_copy:
                self.title.setFocus()
                self.title.selectAll()
                self.status.setText("Copia sin guardar. Conserva los precios del original.")

    def _history_summary(self):
        self.open_summary(self._history_selected())

    def open_output(self):
        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(str(self.storage_dir))
        except OSError as exc:
            QMessageBox.warning(self, "Carpeta", str(exc))

    def eventFilter(self, watched, event):
        # La rueda debe desplazar el formulario sin cambiar tarifas, plazos o fechas.
        if event.type() == QEvent.Type.Wheel and isinstance(watched, (QComboBox, QAbstractSpinBox)):
            if not isinstance(watched, QComboBox) or not watched.view().isVisible():
                event.ignore()
                return True
        elif event.type() == QEvent.Type.Polish:
            # Menús de copiar y pegar y avisos emergentes: Qt los crea por su cuenta, con esquinas rectas.
            if isinstance(watched, QMenu) and watched.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) is False:
                MenuSkin(watched)
            elif watched.inherits("QTipLabel"):
                watched.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
                watched.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        return super().eventFilter(watched, event)

    def review_clients(self, path):
        self.show_page("contacts")
        self.contacts_page.import_contacts(path=path)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "line_table"):
            compact, small = self.width() < 1120, self.width() < 1010
            tighten(self, small)
            for control in self.navigation.values():
                set_property(control, "tight", compact)
            for control in (self.guide_button, self.data_button):
                set_property(control, "tight", compact)
            self.sidebar.setFixedWidth(188 if compact else 220)
            self.summary_panel.setFixedWidth(275 if self.width() < 980 else 291 if compact else 318)
            self.line_table.setColumnHidden(2, self.width() < 1190)
            self.line_table.setColumnHidden(3, self.width() < 1080)
            self.line_table.setColumnWidth(1, 84)
            self.line_table.setColumnWidth(4, 108)
            self.quantity.setFixedWidth(96 if self.width() < 1010 else 112)
            if not self.quantity.text():
                self._product_hint()
            if hasattr(self, "contacts_page"):
                low, tall = self.height() < 605, self.height() >= 820
                inset, edge = 12 if compact else 28 if self.width() >= 1400 else 24, 8 if low else 24 if tall else 18
                for page in (self.views["history"], self.views["catalog"], self.contacts_page, self.invoices_page, self.dashboard_page):
                    page.layout().setContentsMargins(inset, edge, inset, edge)
                    page.layout().setSpacing(8 if low else 16)
                for content in (self.history_content, self.catalog_content, self.contacts_page.content, self.invoices_page.content,
                                self.dashboard_page.content):
                    margin = 14 if compact or low else 24 if tall else 20
                    content.setContentsMargins(margin, margin, margin, margin)
                    content.setSpacing(8 if low else 18 if tall else 14)
                self.product_table.setColumnHidden(2, small)
                self.product_table.setColumnHidden(3, compact)
                self.history_table.setColumnHidden(4, small)
                self.history_table.setColumnWidth(1, 190 if small else 222)
                self.dashboard_page.year.setFixedWidth(116 if small else 132)
                self.contacts_page.table.setColumnHidden(4, compact)
                self.contacts_page.table.setColumnWidth(3, 116 if compact else 143)
                self.invoices_page.hint.setVisible(self.height() >= 535)
                for column, width in enumerate((142, 104, 138, 122) if small else (142, 110, 148, 126) if compact else (156, 110, 148, 134), 1):
                    self.invoices_page.table.setColumnWidth(column, width)
            self.fixed_note.setVisible(self.width() >= 1170 and not self.price_changes and bool(self.lines))
            # Con altura, cada grupo lleva su título. Sin ella basta una línea fina con aire a los lados.
            roomy, titled = self.height() >= 600, self.height() >= 720
            for heading in self.nav_groups:
                heading.setVisible(titled)
            for index, divider in enumerate(self.nav_dividers):
                divider.setVisible(self.height() >= 540 and not titled or index == 0 and roomy and not titled)
                gap = 6 if roomy else 3
                divider.layout().setContentsMargins(12, gap, 12, gap)
            edge = 6 if compact else 10
            self.sidebar.layout().setSpacing(6 if tall else 4 if roomy else 1)
            self.sidebar.layout().setContentsMargins(edge + 10, 24 if roomy else 16, edge, 20 if roomy else 16)
            self.brand.setVisible(self.height() >= 515)
            self.sidebar.layout().activate()
            if self.sidebar.current:
                self.sidebar.select(self.sidebar.current, animate=False)
            # Los campos que no se están editando enseñan el principio de su texto.
            for field in (self.customer, self.title, self.product_combo):
                edit = field.lineEdit() if isinstance(field, QComboBox) else field
                if self.focusWidget() not in (field, edit):
                    edit.setCursorPosition(0)
            self._fit_budget()
            self._fit_page()
            QTimer.singleShot(0, self._fit_page)

    def closeEvent(self, event):
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("BJC DOVIER SL · Gestión")
    prepare_application(app)
    QLocale.setDefault(QLocale("es_ES"))
    translations = QTranslator(app)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translations.load("qtbase_es", folder):
        app.installTranslator(translations)
    try:
        window = CostCalculatorWindow()
    except Exception as exc:
        QMessageBox.critical(None, "No se pudo abrir la aplicación", str(exc))
        return 1
    app.installEventFilter(window)
    window.show()
    if len(sys.argv) == 3 and sys.argv[1] == "--revisar-clientes":
        QTimer.singleShot(0, lambda: window.review_clients(sys.argv[2]))
    return app.exec()
