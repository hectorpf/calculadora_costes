import base64
import os
import tempfile
from datetime import datetime
from decimal import Decimal
from html import escape
from pathlib import Path

import pymupdf as pdf

from .calculator import format_money, format_number, line_cost
from .invoice import company_config, font, wrapped
from .storage import ID_PATTERN, lines_from_record


def export_budget(record, project_root: Path, directory: Path) -> Path:
    if not ID_PATTERN.fullmatch(record["id"]):
        raise ValueError("El identificador del presupuesto no es válido.")
    template = (project_root / "templates" / "presupuesto.html.tpl").read_text(encoding="utf-8-sig")
    image = base64.b64encode((project_root / "assets" / "brand" / "logo.png").read_bytes()).decode("ascii")
    rows = []
    for line in lines_from_record(record):
        quantity = f"{line.quantity:,}".replace(",", ".")
        rows.append(f"<tr><td>{escape(line.product.name)}<small>{escape(line.product.unit)}</small></td>"
                    f"<td>{quantity}</td><td>{format_money(line.product.fixed_cost)}</td>"
                    f"<td>{format_number(line.product.unit_cost, 4)} €</td><td>{format_money(line_cost(line))}</td></tr>")
    mode = "sobre coste" if record["benefit_mode"] == "markup" else "de margen sobre venta"
    values = {
        "logo": image, "id": record["id"], "customer": escape(record["customer"]),
        "title": escape(record["title"]), "date": escape(record["created_at"][:10]),
        "rows": "".join(rows), "mode": mode,
        "percent": escape(record["benefit_percent"].replace(".", ",")),
    }
    for key in ("fixed_total", "variable_total", "base_cost", "benefit_amount", "final_price"):
        values[key] = format_money(Decimal(record["totals"][key]))
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{record['id']}.html"
    path.write_text(template, encoding="utf-8")
    return path


def export_offer(record, project_root: Path, directory: Path) -> Path:
    """Genera una oferta desde una lista explícita de datos que puede ver el cliente."""
    if not ID_PATTERN.fullmatch(record["id"]):
        raise ValueError("El identificador del presupuesto no es válido.")
    company = company_config(project_root)
    date_text = datetime.fromisoformat(record["created_at"]).strftime("%d/%m/%Y")
    total = format_money(Decimal(record["totals"]["final_price"]))
    logo = project_root / "assets/brand/logo.png"
    navy, blue, muted = (0.06, 0.16, 0.34), (0.09, 0.28, 0.61), (0.25, 0.34, 0.46)
    pale, white = (0.93, 0.96, 1), (1, 1, 1)

    def put(value, x, y, size=11, *, bold=False, color=navy, right=False):
        kind = "bold" if bold else "regular"
        if right:
            x -= font(kind)[0].text_length(value, fontsize=size)
        page.insert_text((x, y), value, fontname="BJC"+kind, fontsize=size, color=color)

    def block(value, width, size=11):
        return wrapped(" ".join(str(value).split()), width, "regular", size)

    def start_page():
        nonlocal page
        page = document.new_page(width=595, height=842)
        for kind in ("regular", "bold"):
            page.insert_font(fontname="BJC"+kind, fontfile=str(font(kind)[1]))
        page.insert_image(pdf.Rect(38, 31, 169, 96), filename=str(logo))
        put("Presupuesto", 553, 59, 24, bold=True, right=True)
        # El identificador debe poder copiarse sin guiones opcionales de la fuente Arial.
        reference = f"{record['id']}   ·   {date_text}"
        x = 553 - pdf.get_text_length(reference, fontname="helv", fontsize=11)
        page.insert_text((x, 84), reference, fontname="helv", fontsize=11, color=muted)
        page.draw_line((42,111), (553,111), color=blue, width=1.5)
        y = 140
        for caption, key in (("Cliente", "customer"), ("Trabajo", "title")):
            put(caption, 42, y, 11, bold=True, color=blue)
            for line in block(record[key], 418, 12):
                put(line, 132, y, 12)
                y += 16
            y += 7
        if record.get("synthetic", True):
            put("Ejemplo con tarifas de prueba. Sin validez comercial.", 42, y+5, 11, bold=True, color=(0.56, 0.29, 0.01))
            y += 26
        if y > 490:
            raise ValueError("El nombre o la referencia son demasiado largos para el PDF. Acórtalos en el presupuesto.")
        page.draw_rect((42, y, 553, y+31), color=None, fill=pale)
        put("Servicio", 53, y+20, 10, bold=True, color=blue)
        put("Cantidad", 422, y+20, 10, bold=True, color=blue, right=True)
        put("Unidad", 446, y+20, 10, bold=True, color=blue)
        return y+31

    with pdf.open() as document:
        page = None
        y = start_page()
        for line in lines_from_record(record):
            name, unit = block(line.product.name, 265), block(line.product.unit, 98)
            height = 20 + 15 * max(len(name), len(unit))
            if y + height > 664:
                y = start_page()
            if y + height > 664:
                raise ValueError("El nombre del servicio es demasiado largo para mostrarlo completo en el PDF.")
            for i, part in enumerate(name):
                put(part, 53, y+21+i*15)
            put(f"{line.quantity:,}".replace(",", "."), 422, y+21, right=True)
            for i, part in enumerate(unit):
                put(part, 446, y+21+i*15)
            y += height
            page.draw_line((42,y), (553,y), color=(0.82,0.87,0.93), width=0.6)
        if font("bold")[0].text_length(total, fontsize=18) > 206:
            raise ValueError("Revisa el importe total antes de crear el PDF.")
        page.draw_rect((222,y+22,553,y+73), color=None, fill=blue)
        put("Total sin IVA", 238, y+52, 12, bold=True, color=white)
        put(total, 538, y+54, 18, bold=True, color=white, right=True)
        for i, page in enumerate(document, 1):
            page.draw_line((42,765), (553,765), color=(0.76,0.83,0.93))
            put(company["nombre_empresa"], 42, 785, 10, bold=True)
            put(f"{company['telefono']}    ·    {company['email']}", 42, 802, 10, color=muted)
            put(f"{i} de {len(document)}", 553, 802, 10, right=True, color=muted)
        document.set_metadata({"title": f"Presupuesto {record['id']}", "author": company["nombre_empresa"]})
        document.subset_fonts()
        data = document.tobytes(garbage=4, deflate=True)

    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"Presupuesto {record['id']}.pdf"
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path
