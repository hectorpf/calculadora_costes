"""Comprobación reproducible de Qt con datos temporales; ejecutar cuando se solicite."""
import json
import tempfile
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from calculadora_costes.ui import CostCalculatorWindow

ROOT = Path(__file__).resolve().parents[1]
results = []
(ROOT / "work").mkdir(exist_ok=True)


def screenshot(window, name):
    window.repaint()
    QApplication.processEvents()
    # PNG opaco de nuestros widgets; no depende del foco ni captura otras aplicaciones.
    frame = window.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    if not frame.save(str(ROOT / "work" / name)):
        raise OSError(f"No se pudo guardar la captura {name}")


application = QApplication.instance() or QApplication([])
with tempfile.TemporaryDirectory() as directory:
    window = CostCalculatorWindow(project_root=ROOT, storage_dir=Path(directory))
    try:
        window.resize(1115, 628)
        window.show()
        application.processEvents()
        assert not window.save_button.isEnabled()
        window.show_page("history")
        screenshot(window, "qa_historial_vacio.png")
        window.load_example()
        assert window.result.base_cost == Decimal("7495.00")
        assert window.result.benefit_amount == Decimal("1873.75")
        assert window.result.final_price == Decimal("9368.75")
        assert window.save_button.isEnabled()
        results.append("Ejemplo 4000 libros: 7495 + 1873.75 = 9368.75 EUR")
        screenshot(window, "qa_presupuesto.png")
        window.resize(1120, 628)
        application.processEvents()
        for control in (window.save_button, window.preview_button, window.invoice_button):
            position = control.mapTo(window, QPoint())
            assert position.y() + control.height() <= window.height()
        window.save_button.click()
        assert window.saved_record is not None
        assert window.preview_button.isEnabled()
        assert window.invoice_button.isEnabled()
        saved_id = window.saved_record["id"]
        window.show_page("history")
        assert window.history_table.rowCount() == 1
        window.history_table.selectRow(0)
        window.load_record()
        assert window.saved_record["id"] == saved_id
        assert window.result.final_price == Decimal("9368.75")
        results.append("Guardar y reabrir conserva importes y habilita el resumen")
        window.benefit_percent.setText("100")
        window.benefit_mode.setCurrentText("Margen sobre venta")
        assert window.result is None and not window.save_button.isEnabled()
        window.benefit_percent.setText("20")
        assert window.result.final_price == Decimal("9368.75")
        assert window.saved_record is None and not window.preview_button.isEnabled()
        results.append("Margen 100% bloqueado; margen 20% equivale a recargo 25%")
        window.quantity.setText("100")
        window.add_line()
        assert len(window.lines) == 1 and window.lines[0].quantity == 4100
        assert window.result.fixed_total == Decimal("95.00")
        results.append("Añadir el mismo servicio agrupa unidades y no duplica preparación")
        updated = [replace(product, unit_cost=Decimal("8")) for product in window.products]
        with patch("calculadora_costes.ui.load_catalog", return_value=updated):
            window.reload_catalog()
        assert window.lines[0].product.unit_cost == Decimal("1.85")
        window.reload_catalog()
        assert window.product_table.rowCount() == 20
        window.search.setText("Wire-O")
        assert window.product_table.rowCount() == 1
        window.search.clear()
        results.append("Catálogo, búsqueda y actualización sin alterar el presupuesto existente")
        screenshot(window, "qa_catalogo.png")
        (ROOT / "work" / "qa_app_result.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"checks": len(results), "results": results}, ensure_ascii=False))
    finally:
        window.lines = []
        window.close()
