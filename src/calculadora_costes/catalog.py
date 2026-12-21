import unicodedata
from pathlib import Path

from openpyxl import load_workbook

from .calculator import money, parse_decimal
from .models import Product

HEADERS = ("codigo", "producto", "categoria", "unidad", "coste fijo", "coste unitario", "activo", "notas")


def _header(value):
    text = unicodedata.normalize("NFD", str(value or "").strip().lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.replace("(€)", "").strip()


def load_catalog(path: Path) -> list[Product]:
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Selecciona un Excel .xlsx con la hoja Productos.")
    if not path.is_file():
        raise ValueError(f"No se encuentra el catálogo {path.name}.")
    if path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("El catálogo es demasiado grande; usa un archivo de menos de 10 MB.")
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(f"No se puede abrir {path.name}. Comprueba que sea un Excel válido.") from exc
    try:
        if "Productos" not in workbook.sheetnames:
            raise ValueError("El Excel necesita una hoja llamada Productos.")
        sheet = workbook["Productos"]
        if sheet.max_row is not None and sheet.max_row > 5000:
            raise ValueError("El catálogo admite hasta 5.000 filas.")
        iterator = iter(sheet.iter_rows(values_only=True))
        positions = None
        header_row = 0
        for number, row in enumerate(iterator, 1):
            keys = [_header(value) for value in row]
            if all(key in keys for key in HEADERS):
                positions = {key: keys.index(key) for key in HEADERS}
                header_row = number
                break
            if number >= 20:
                break
        if positions is None:
            raise ValueError("Conserva las ocho columnas del Excel de ejemplo: Código, Producto, Categoría, Unidad, Coste fijo (€), Coste unitario (€), Activo y Notas.")
        products, codes = [], set()
        for number, row in enumerate(iterator, header_row + 1):
            if number > 5000:
                raise ValueError("El catálogo admite hasta 5.000 filas.")
            values = {key: row[index] if index < len(row) else None for key, index in positions.items()}
            if all(value is None or str(value).strip() == "" for value in values.values()):
                continue
            code = str(values["codigo"] or "").strip()
            name = str(values["producto"] or "").strip()
            if not code or not name:
                raise ValueError(f"Fila {number}: rellena Código y Producto.")
            if code.casefold() in codes:
                raise ValueError(f"Fila {number}: el código {code} está duplicado.")
            codes.add(code.casefold())
            fixed = parse_decimal(values["coste fijo"] if values["coste fijo"] is not None else "", field_name=f"el coste fijo de {name} (fila {number})")
            unit = parse_decimal(values["coste unitario"] if values["coste unitario"] is not None else "", field_name=f"el coste unitario de {name} (fila {number})")
            for field, amount in (("coste fijo", fixed), ("coste unitario", unit)):
                if amount < 0:
                    raise ValueError(f"Fila {number}. El {field} no puede ser negativo.")
                try:
                    money(amount)
                except ArithmeticError as exc:
                    raise ValueError(f"Fila {number}. El {field} es demasiado grande. Comprueba los decimales.") from exc
            active = _header(values["activo"])
            if active not in ("si", "no"):
                raise ValueError(f"Fila {number}: Activo debe ser Sí o No.")
            products.append(Product(code, name, str(values["categoria"] or "Otros"),
                                    str(values["unidad"] or "unidad"), fixed, unit,
                                    str(values["notas"] or ""), active == "si"))
        if not products or not any(product.active for product in products):
            raise ValueError("El catálogo necesita al menos un producto activo.")
        return products
    finally:
        workbook.close()
