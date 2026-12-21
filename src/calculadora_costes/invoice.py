"""Factura editable y PDF vectorial sobre la plantilla recibida de la empresa."""

import copy
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path

import pymupdf as pdf

from .calculator import line_cost, money, parse_decimal
from .business import BusinessStore, DOCUMENT_PATTERN, cents, valid_date
from .storage import ID_PATTERN, lines_from_record, write_json

ZERO = Decimal("0")
PRICE_STEP = Decimal("0.0001")
NUMBER_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9/_. -]{0,39}")
COMPANY_FIELDS = ("nombre_empresa", "direccion", "localidad", "telefono", "fax", "email", "pie_registro", "pie_contacto", "nif")


def decimal_text(value, places=2):
    return f"{value:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def iso_date(value):
    try:
        return date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        try:
            return datetime.strptime(value.strip(), "%d/%m/%Y").date().isoformat()
        except ValueError as exc:
            raise ValueError("Escribe una fecha válida con el formato DD/MM/AAAA.") from exc


def display_date(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def company_config(project_root):
    config = json.loads((Path(project_root) / "config/empresa.json").read_text(encoding="utf-8-sig"))
    for key in COMPANY_FIELDS:
        if not isinstance(config.get(key), str):
            raise ValueError(f"Falta el campo {key} en la configuración de empresa.")
    return config


def normalize_invoice(value, *, final=False):
    """Valida borradores del disco y campos editados antes de renderizar o guardar."""
    result = copy.deepcopy(value)
    try:
        if result["schema_version"] != 1 or result["currency"] != "EUR":
            raise ValueError("Formato de factura no compatible.")
        if not ID_PATTERN.fullmatch(result["budget_id"]):
            raise ValueError("La factura debe pertenecer a un presupuesto guardado.")
        for key in ("number", "payment_method"):
            if not isinstance(result[key], str):
                raise ValueError("Los datos de la factura no son válidos.")
            result[key] = result[key].strip()
        if not NUMBER_PATTERN.fullmatch(result["number"]) or result["number"].endswith((".", " ")):
            raise ValueError("El número debe tener entre 1 y 40 letras, cifras, barras, guiones o puntos.")
        if len(result["payment_method"]) > 100:
            raise ValueError("La forma de pago es demasiado larga.")
        for key in ("date", "due_date", "shipping_date"):
            result[key] = iso_date(result[key])
        for key, limit in (("name", 160), ("address", 600), ("nif", 35), ("code", 35)):
            text = result["customer"][key]
            if not isinstance(text, str) or len(text) > limit:
                raise ValueError("Los datos del cliente son demasiado largos o no son válidos.")
            result["customer"][key] = text.strip()
        for key in COMPANY_FIELDS:
            if not isinstance(result["company"][key], str) or len(result["company"][key]) > 500:
                raise ValueError("Los datos de la empresa no son válidos.")
        if not isinstance(result["synthetic"], bool):
            raise ValueError("El indicador de demostración no es válido.")
        if not isinstance(result["lines"], list) or not 1 <= len(result["lines"]) <= 250:
            raise ValueError("La factura necesita entre 1 y 250 conceptos o notas.")
        sale_count = 0
        for row in result["lines"]:
            if row["kind"] not in ("service", "note"):
                raise ValueError("Tipo de concepto no compatible.")
            for key, limit in (("code", 40), ("description", 2000)):
                if not isinstance(row[key], str) or len(row[key]) > limit:
                    raise ValueError("El código o el concepto es demasiado largo.")
            if row["kind"] == "note":
                continue
            sale_count += 1
            for key, places in (("quantity", 2), ("unit_price", 4), ("vat", 2)):
                number = parse_decimal(row[key], field_name={"quantity": "cantidad", "unit_price": "precio", "vat": "IVA"}[key])
                if number < ZERO or number > Decimal("1000000000"):
                    raise ValueError("Cantidades y precios deben estar entre 0 y 1.000.000.000.")
                step = Decimal(1).scaleb(-places)
                if number != number.quantize(step):
                    raise ValueError(f"{key}: admite como máximo {places} decimales.")
                row[key] = str(number.quantize(step))
            if Decimal(row["quantity"]) <= ZERO or Decimal(row["vat"]) > 100:
                raise ValueError("La cantidad debe ser positiva y el IVA debe estar entre 0 y 100 %.")
            if not row["description"].strip():
                raise ValueError("Escribe una descripción para cada concepto facturado.")
        if not sale_count:
            raise ValueError("Añade al menos un concepto facturado.")
        advance = parse_decimal(result["advances"], field_name="anticipos")
        if advance < ZERO or advance != money(advance):
            raise ValueError("El anticipo debe ser positivo o cero y tener como máximo dos decimales.")
        result["advances"] = str(money(advance))
        if result.get("contact_id") is not None and not re.fullmatch(r"[0-9a-f]{32}", result["contact_id"]):
            raise ValueError("La empresa seleccionada no es válida.")
        if result.get("production_cost") is not None:
            cost = parse_decimal(result["production_cost"])
            if cost < 0 or money(cost) != cost:
                raise ValueError("El coste de producción vinculado no es válido.")
            result["production_cost"] = str(cost)
        if result.get("advance_date"):
            result["advance_date"] = valid_date(result["advance_date"], actual=True)
        if result.get("_document_id"):
            if not DOCUMENT_PATTERN.fullmatch(result["_document_id"]) or result["_document_id"] != invoice_folder(result["number"]):
                raise ValueError("Al rehacer una factura se conserva el número. Usa Duplicar para emitir otra.")
            if type(result.get("_revision")) is not int or result["_revision"] < 1:
                raise ValueError("La versión de la factura no es válida.")
        totals = invoice_totals(result)
        if len(totals["taxes"]) > 4:
            raise ValueError("La plantilla admite hasta cuatro tipos de IVA en una factura.")
        if advance > totals["gross"]:
            raise ValueError("Los anticipos no pueden superar el total con IVA.")
        if final:
            if not all(result["customer"][key] for key in ("name", "address", "nif")):
                raise ValueError("Completa el nombre, la dirección y el CIF/NIF del cliente sobre la hoja.")
            if not result["company"]["nombre_empresa"].strip() or not result["company"]["nif"].strip():
                raise ValueError("Completa el nombre y el CIF/NIF de la empresa.")
        return result
    except (KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        raise ValueError("Los datos de la factura están incompletos o son inválidos.") from exc


def invoice_totals(invoice):
    bases = {}
    for row in invoice["lines"]:
        if row["kind"] == "service":
            rate = Decimal(row["vat"])
            bases[rate] = bases.get(rate, ZERO) + money(Decimal(row["quantity"]) * Decimal(row["unit_price"]))
    taxes = [{"rate": rate, "base": base, "amount": money(base * rate / 100)} for rate, base in sorted(bases.items())]
    base = sum((row["base"] for row in taxes), ZERO)
    vat = sum((row["amount"] for row in taxes), ZERO)
    gross = base + vat
    return {"base": base, "vat": vat, "gross": gross, "advances": Decimal(invoice["advances"]),
            "total": gross - Decimal(invoice["advances"]), "taxes": taxes}


def invoice_from_budget(budget, config, number):
    """Distribuye venta, conserva cantidades y cuadra exactamente el total del presupuesto."""
    if not ID_PATTERN.fullmatch(budget["id"]):
        raise ValueError("Guarda primero el presupuesto.")
    now = date.today()
    lines = lines_from_record(budget)
    base, target = Decimal(budget["totals"]["base_cost"]), Decimal(budget["totals"]["final_price"])
    factor = target / base if base else Decimal(1)
    rows, remaining = [], target
    for index, line in enumerate(lines):
        sale = money(line_cost(line) * factor) if index < len(lines)-1 else remaining
        sale = min(sale, remaining)
        remaining -= sale
        unit = (line.product.unit_cost * factor).quantize(PRICE_STEP, rounding=ROUND_HALF_UP)
        if money(unit * line.quantity) > sale:
            unit = (sale / line.quantity).quantize(PRICE_STEP, rounding=ROUND_DOWN)
        variable = money(unit * line.quantity)
        rows.append({"kind": "service", "code": line.product.code, "description": line.product.name,
                     "quantity": str(line.quantity), "unit_price": str(unit), "vat": config["iva_por_defecto"]})
        preparation = sale - variable
        if preparation:
            rows.append({"kind": "service", "code": "", "description": f"Preparación · {line.product.name}",
                         "quantity": "1", "unit_price": str(preparation), "vat": config["iva_por_defecto"]})
    if config.get("iban"):
        rows.extend([{"kind": "note", "code": "", "description": ""},
                     {"kind": "note", "code": "", "description": "Nº CUENTA TRANSFERENCIA:"},
                     {"kind": "note", "code": "", "description": config["iban"]}])
    return normalize_invoice({
        "schema_version": 1, "budget_id": budget["id"], "number": number, "currency": "EUR",
        "synthetic": budget.get("synthetic", True), "date": now.isoformat(),
        "due_date": (now + timedelta(days=int(config["plazo_pago_dias"]))).isoformat(),
        "shipping_date": now.isoformat(), "payment_method": config["forma_pago"], "advances": "0.00",
        "customer": {"name": budget["customer"], "address": "", "nif": "", "code": ""},
        "company": {key: config[key] for key in COMPANY_FIELDS}, "lines": rows,
        "contact_id": budget.get("contact_id"), "production_cost": str(base),
    })


@dataclass(frozen=True)
class InvoiceField:
    """La geometría compartida dirige texto PDF y zonas editables de la hoja."""
    key: tuple
    rect: tuple
    text: str
    title: str
    size: float = 9.55
    bold: bool = False
    multiline: bool = False
    numeric: bool = False


@lru_cache(maxsize=3)
def font(kind):
    filename = {"regular": "arial.ttf", "bold": "arialbd.ttf", "concept": "micross.ttf"}[kind]
    path = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / filename
    if not path.is_file():
        raise ValueError(f"Falta la tipografía Windows {filename}, necesaria para reproducir la factura.")
    return pdf.Font(fontfile=str(path)), path


def wrapped(text, width, kind, size):
    """Ajusta por métricas PDF y conserva saltos manuales y palabras largas."""
    measure, rows = font(kind)[0], []
    for paragraph in text.split("\n"):
        if measure.text_length(paragraph, fontsize=size) <= width:
            rows.append(paragraph)
            continue
        current = ""
        for word in paragraph.split():
            proposed = f"{current} {word}".strip()
            if measure.text_length(proposed, fontsize=size) <= width:
                current = proposed
                continue
            if current:
                rows.append(current)
                current = ""
            for char in word:
                if current and measure.text_length(current+char, fontsize=size) > width:
                    rows.append(current)
                    current = ""
                current += char
        rows.append(current)
    return rows or [""]


def invoice_digest(invoice):
    data = {key: value for key, value in normalize_invoice(invoice).items()
            if key not in ("created_at", "pdf_sha256", "_document_id", "_revision", "_draft_stamp")}
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def render_invoice(value, project_root):
    """Renderiza en memoria: solo el guardado final escribe el PDF mostrado."""
    invoice = normalize_invoice(value)
    totals = invoice_totals(invoice)
    template = Path(project_root) / "templates/factura_base.pdf"
    if not template.is_file():
        raise ValueError("No se encuentra la plantilla de factura de la empresa.")
    row_layout = []
    for i, row in enumerate(invoice["lines"]):
        description = wrapped(row["description"], 235, "concept", 7.888)
        code = wrapped(row["code"], 57, "regular", 8)
        height = max(17.01, max(len(description), len(code))*10+7.01)
        if height > 192:
            raise ValueError(f"El concepto {i+1} ocupa más de una página; divídelo en varias notas o conceptos.")
        row_layout.append((i, row, description, code, height))
    pages, current, used = [], [], 0.0
    for row in row_layout:
        if used+row[-1] > 192:
            pages.append(current)
            current, used = [], 0.0
        current.append(row)
        used += row[-1]
    pages.append(current)
    if len(pages) > 30:
        raise ValueError("La factura supera las 30 páginas. Divide los conceptos en varias facturas.")
    fields_by_page = []
    with pdf.open(template) as source, pdf.open() as output:
        for page_index, rows in enumerate(pages):
            output.insert_pdf(source)
            page = output[-1]
            for kind in ("regular", "bold", "concept"):
                page.insert_font(fontname=f"Invoice{kind}", fontfile=str(font(kind)[1]))
            fields = []

            def text_at(text, x, baseline, *, size=9.55, kind="regular", right=None, max_width=None):
                text = str(text)
                length = font(kind)[0].text_length(text, fontsize=size)
                if max_width is not None and length > max_width+.1:
                    raise ValueError(f"El texto «{text[:45]}» no cabe en su casilla. Acórtalo o usa saltos de línea.")
                if right is not None:
                    x = right-length
                if text:
                    page.insert_text((x, baseline), text, fontsize=size, fontname=f"Invoice{kind}", color=(0, 0, 0))

            def field(key, rect, text, title, *, baseline=None, size=9.55, bold=False, multiline=False,
                      numeric=False, right=None, max_lines=1, step=14):
                kind = "bold" if bold else "regular"
                x0, y0, x1, y1 = rect
                lines = wrapped(text, x1-x0, kind, size) if multiline else [text]
                if len(lines) > max_lines:
                    raise ValueError(f"{title}: el texto no cabe en la zona de la plantilla.")
                for n, line in enumerate(lines):
                    text_at(line, x0, (baseline or y0+size)+n*step, size=size, kind=kind, right=right, max_width=x1-x0)
                fields.append(InvoiceField(key, rect, text, title, size, bold, multiline, numeric))
                return len(lines)

            company = invoice["company"]
            field(("company", "nombre_empresa"), (141.73, 46, 335, 63.5), company["nombre_empresa"], "Empresa",
                  baseline=59.83, size=13.37, bold=True)
            for key, title, baseline, prefix in (
                ("direccion", "Dirección de empresa", 72.57, ""), ("localidad", "Localidad de empresa", 83.91, ""),
                ("telefono", "Teléfono de empresa", 95.25, "Telf: "), ("fax", "Fax", 106.58, "Fax:"),
                ("email", "Correo de empresa", 118.05, "Email : "),
            ):
                text_at(prefix+company[key], 141.73, baseline, size=8.595, kind="bold", max_width=193)
                fields.append(InvoiceField(("company", key), (141.73, baseline-8, 335, baseline+3), company[key], title, 8.595, True))
            field(("date",), (490, 73, 574.58, 87), display_date(invoice["date"]), "Fecha de factura",
                  baseline=83.09, bold=True, right=574.58)
            field(("number",), (483, 88, 574.58, 101), invoice["number"], "Número de factura",
                  baseline=97.26, bold=True, right=574.58)
            for key, title, y in (("code", "Código cliente", 170.96), ("due_date", "Fecha de vencimiento", 193.64),
                                  ("payment_method", "Forma de pago", 216.32), ("shipping_date", "Fecha de envío", 238.99)):
                path = ("customer", "code") if key == "code" else (key,)
                value = invoice["customer"]["code"] if key == "code" else invoice[key]
                if "date" in key:
                    value = display_date(value)
                field(path, (133.72, y-10, 262, y+4), value, title, baseline=y)
            name_lines = field(("customer", "name"), (355.18, 140, 574.58, 167.5), invoice["customer"]["name"], "Nombre del cliente",
                               baseline=152.14, size=10.505, bold=True, multiline=True, max_lines=2, step=13.89)
            address_y = 166.03+(name_lines-1)*13.89
            address_lines = wrapped(invoice["customer"]["address"], 219.4, "bold", 10.505)
            if len(address_lines) > 5-name_lines:
                raise ValueError("La dirección del cliente no cabe. Usa hasta cuatro líneas breves.")
            address_steps = [0, 14.09, 26.17, 40.26]
            for n, line in enumerate(address_lines):
                text_at(line, 355.18, address_y+address_steps[n], size=10.505, kind="bold", max_width=219.4)
            fields.append(InvoiceField(("customer", "address"), (355.18, address_y-10, 574.58, 229),
                                       invoice["customer"]["address"], "Dirección, localidad y país del cliente", 10.505, True, True))
            field(("customer", "nif"), (445.89, 239, 574.58, 255), invoice["customer"]["nif"], "CIF/NIF del cliente",
                  baseline=249.20, bold=True)
            y = 286.87
            for i, row, description, codes, height in rows:
                for n, line in enumerate(codes):
                    text_at(line, 22.4, y+10.18+n*10, size=8, max_width=57)
                for n, line in enumerate(description):
                    text_at(line, 85.08, y+10.18+n*10, size=7.888, kind="concept", max_width=235)
                fields.extend([
                    InvoiceField(("lines", i, "code"), (22.4, y+1, 80, y+height-1), row["code"], "Código del artículo", 8),
                    InvoiceField(("lines", i, "description"), (85.08, y+1, 321, y+height-1), row["description"],
                                 "Concepto" if row["kind"] == "service" else "Nota", 7.888, False, True),
                ])
                if row["kind"] == "service":
                    for key, title, x0, right, places in (
                        ("quantity", "Cantidad", 325, 383.22, 2), ("unit_price", "Precio unitario sin IVA", 387, 456.92, 4),
                        ("vat", "IVA (%)", 540, 575.97, 2),
                    ):
                        field(("lines", i, key), (x0, y+1, right, y+15), decimal_text(Decimal(row[key]), places),
                              title, baseline=y+10.92, right=right, numeric=True)
                    text_at(decimal_text(money(Decimal(row["quantity"])*Decimal(row["unit_price"]))),
                            462, y+10.92, right=536.29, max_width=74)
                y += height
            if page_index == len(pages)-1:
                for n, tax in enumerate(totals["taxes"]):
                    baseline = 517.46+n*(12.4 if len(totals["taxes"]) == 4 else 14.84)
                    for value, right, width in ((tax["rate"], 51.63, 30), (tax["base"], 121.04, 60), (tax["amount"], 189.07, 66)):
                        text_at(decimal_text(value), right-width, baseline, right=right, max_width=width)
                for key, baseline in (("base", 505.45), ("vat", 528.13), ("gross", 550.81)):
                    text_at(decimal_text(totals[key]), 477, baseline, right=574.58, max_width=97)
                field(("advances",), (477, 563, 574.58, 579), decimal_text(totals["advances"]), "Anticipos",
                      baseline=573.48, right=574.58, numeric=True)
                text_at(decimal_text(totals["total"])+" €", 476, 596.47, right=574.58, size=10.505, kind="bold", max_width=99)
            for key, baseline in (("pie_registro", 793.25), ("pie_contacto", 802.04)):
                text = company[key]
                length = font("regular")[0].text_length(text, fontsize=7.64)
                text_at(text, 258-length/2, baseline, size=7.64, max_width=476)
                fields.append(InvoiceField(("company", key), (20, baseline-7.5, 496, baseline+1), text, "Pie de factura", 7.64))
            text_at(f"{page_index+1} de {len(pages)}", 547.67, 796.93, size=7.64, max_width=32)
            fields_by_page.append(fields)
        output.set_metadata({"title": f"Factura {invoice['number']}", "author": invoice["company"]["nombre_empresa"],
                             "subject": invoice_digest(invoice)})
        output.subset_fonts()
        return output.tobytes(garbage=4, deflate=True), fields_by_page


def invoice_folder(number):
    slug = re.sub(r"[^A-Z0-9-]", "_", number.upper()).strip("._ ")
    suffix = hashlib.sha256(number.strip().casefold().encode("utf-8")).hexdigest()[:10]
    return f"Factura_{slug}_{suffix}"


class InvoiceStore:
    """Archiva versiones inmutables; la base de gestión elige una única versión vigente."""
    def __init__(self, directory, project_root):
        self.directory, self.project_root = Path(directory), Path(project_root)
        self.business = BusinessStore(directory)
        self.archive_warnings = []

    def suggested_number(self, config):
        now = date.today()
        try:
            prefix = config["serie_factura"].format(year=now.year, yy=f"{now.year%100:02}")
            start, digits = int(config["siguiente_numero"]), int(config["digitos_numero"])
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Revisa la serie y el siguiente número en la configuración de empresa.") from exc
        if not 1 <= start <= 999999999 or not 1 <= digits <= 9:
            raise ValueError("La configuración de numeración no es válida.")
        records, _ = self.list_records()
        used = [int(r["number"][len(prefix):]) for r in records
                if r["number"].startswith(prefix) and r["number"][len(prefix):].isdigit()]
        number = max([start-1]+used)+1
        while (self.directory / "facturas" / invoice_folder(f"{prefix}{number:0{digits}d}")).exists():
            number += 1
        return f"{prefix}{number:0{digits}d}"

    def draft_path(self, identifier):
        if not ID_PATTERN.fullmatch(identifier) and not DOCUMENT_PATTERN.fullmatch(identifier):
            raise ValueError("Identificador de borrador no válido.")
        return self.directory / "borradores_factura" / f"{identifier}.json"

    def load_draft(self, identifier):
        path = self.draft_path(identifier)
        if not path.exists():
            return None
        invoice = normalize_invoice(json.loads(path.read_text(encoding="utf-8-sig")))
        if invoice.get("_document_id", invoice["budget_id"]) != identifier:
            raise ValueError("El borrador pertenece a otro documento.")
        invoice["_draft_stamp"] = invoice_digest(invoice)
        return invoice

    def _check_draft(self, identifier, stamp, *, issuing=None):
        # El mismo bloqueo SQLite protege el cotejo y la escritura entre ventanas.
        current = self.load_draft(identifier)
        if issuing and not stamp and current and current["number"] != issuing:
            return  # Otra factura del mismo presupuesto conserva su propio borrador.
        if (current or {}).get("_draft_stamp") != stamp:
            raise ValueError("El borrador ha cambiado en otra ventana. Tus cambios no se han guardado. "
                             "Comprueba la versión más reciente en Facturas y cobros → Borradores.")

    def save_draft(self, invoice):
        value = normalize_invoice(invoice)
        identifier = value.get("_document_id", value["budget_id"])
        stamp = value.pop("_draft_stamp", None)
        with self.business.connection(write=True) as db:
            if value.get("_revision"):
                row = db.execute("SELECT revision FROM documents WHERE id=?", (identifier,)).fetchone()
                if not row or row[0] != value["_revision"]:
                    raise ValueError("La factura ha cambiado. Abre la versión vigente antes de guardar el borrador.")
            self._check_draft(identifier, stamp)
            write_json(self.draft_path(identifier), value)
            invoice["_draft_stamp"] = invoice_digest(value)

    def discard_draft(self, identifier, stamp):
        with self.business.connection(write=True):
            self._check_draft(identifier, stamp)
            self.draft_path(identifier).unlink()

    def save_final(self, invoice, pdf_bytes):
        invoice = normalize_invoice(invoice, final=True)
        with pdf.open(stream=pdf_bytes, filetype="pdf") as preview:
            if preview.metadata["subject"] != invoice_digest(invoice):
                raise ValueError("La vista previa ha cambiado. Revisa la hoja antes de generar el PDF.")
        document_id = invoice_folder(invoice["number"])
        root = self.directory / "facturas" / document_id
        expected = invoice.get("_revision", 0)
        draft_id = document_id if expected else invoice["budget_id"]
        stamp = invoice.pop("_draft_stamp", None)
        if expected:
            current = self.business.document(document_id)
            if not current or current["revision"] != expected:
                raise ValueError("La factura ha cambiado. Vuelve a abrir su versión vigente.")
            parent = root / "versiones"
            revision = max([expected] + [int(path.name[1:]) for path in parent.glob("v*")
                                         if re.fullmatch(r"v\d{4,}", path.name)]) + 1
            destination = parent / f"v{revision:04d}"
        else:
            parent, destination, revision = root.parent, root, 1
            if destination.exists():
                raise ValueError("Ya existe una factura con ese número. Edítala desde Facturas o usa otro número.")
        parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".factura-", dir=parent))
        try:
            invoice.pop("_document_id", None)
            invoice.pop("_revision", None)
            invoice["created_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
            invoice["pdf_sha256"] = hashlib.sha256(pdf_bytes).hexdigest()
            write_json(temporary / "factura.json", invoice)
            with (temporary / "factura.pdf").open("xb") as stream:
                stream.write(pdf_bytes)
                stream.flush()
                os.fsync(stream.fileno())
            totals = invoice_totals(invoice)
            # Si se corta la corriente entre el renombrado y COMMIT, una publicación
            # incompleta no debe confundirse con una factura antigua sin registrar.
            marker = ".pendiente"
            (temporary / marker).touch()

            def publish():
                self._check_draft(draft_id, stamp, issuing=invoice["number"])
                os.rename(temporary, destination)

            try:
                self.business.publish_invoice(document_id, revision,
                    destination.relative_to(self.directory / "facturas").as_posix(),
                    totals["gross"], totals["advances"], invoice.get("advance_date"),
                    publish, expected_revision=expected)
            except Exception:
                if not temporary.exists() and (destination / marker).exists():
                    # El cambio de nombre llegó a completarse pero el registro pudo fallar.
                    # Solo se revierte nuestra carpeta si SQLite confirma el estado anterior.
                    current = self.business.document(document_id)
                    if (current["revision"] if current else 0) == expected:
                        os.rename(destination, temporary)
                raise
            with suppress(OSError):
                (destination / marker).unlink(missing_ok=True)
        finally:
            if temporary.exists():
                if temporary.parent.resolve() != parent.resolve() or not temporary.name.startswith(".factura-"):
                    raise ValueError("La carpeta temporal no está dentro del archivo de facturas.")
                shutil.rmtree(temporary)
        if stamp:
            # Una edición posterior a la publicación no debe desaparecer al cerrar el editor.
            with suppress(OSError, ValueError, sqlite3.Error):
                self.discard_draft(draft_id, stamp)
        return destination / "factura.pdf"

    def read_final(self, path):
        try:
            path = Path(path)
            relative = path.resolve().relative_to((self.directory / "facturas").resolve())
            raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            invoice = normalize_invoice(raw, final=True)
            revision = 1
            if len(relative.parts) == 4 and relative.parts[1] == "versiones" and re.fullmatch(r"v\d{4,}", relative.parts[2]):
                revision = int(relative.parts[2][1:])
                if revision < 2:
                    raise ValueError("La versión de la factura no es válida.")
            elif len(relative.parts) != 2:
                raise ValueError("La ruta de la factura no es válida.")
            if relative.parts[0] != invoice_folder(invoice["number"]) or path.name != "factura.json":
                raise ValueError("La identificación de la factura no coincide con la carpeta.")
            datetime.fromisoformat(invoice["created_at"])
            if hashlib.sha256(Path(path).with_suffix(".pdf").read_bytes()).hexdigest() != invoice["pdf_sha256"]:
                raise ValueError("El PDF guardado no coincide con la versión confirmada.")
            with pdf.open(Path(path).with_suffix(".pdf")) as document:
                if document.metadata["subject"] != invoice_digest(invoice):
                    raise ValueError("Los datos editables no coinciden con el PDF final.")
            invoice.update(_document_id=relative.parts[0], _revision=revision)
            return invoice
        except (KeyError, TypeError, ValueError, ArithmeticError, RuntimeError) as exc:
            raise ValueError(f"No se puede leer {Path(path).parent.name}: {exc}") from exc

    def list_records(self, budget_id=None):
        records, errors, self.archive_warnings = [], [], []
        archive = self.directory / "facturas"
        with self.business.connection() as db:
            registered = {row["id"]: dict(row) for row in db.execute("SELECT * FROM documents")}
        folders = {p.name for p in archive.glob("Factura_*") if p.is_dir()}
        for document_id in sorted(folders | registered.keys()):
            try:
                if not DOCUMENT_PATTERN.fullmatch(document_id):
                    raise ValueError("Nombre de carpeta de factura no válido.")
                active = registered.get(document_id)
                path = archive / document_id / "factura.json"
                if active:
                    expected = document_id if active["revision"] == 1 else f"{document_id}/versiones/v{active['revision']:04d}"
                    if active["relative_path"] != expected:
                        raise ValueError("La carpeta no coincide con la versión vigente.")
                    record = self.read_final(archive / expected / "factura.json")
                    totals = invoice_totals(record)
                    if (record["_document_id"] != active["id"] or record["_revision"] != active["revision"]
                            or cents(totals["gross"]) != active["gross"] or cents(totals["advances"]) != active["advances"]):
                        raise ValueError("La versión vigente no coincide con el registro de gestión.")
                    if active["revision"] > 1 and (not path.is_file() or not path.with_suffix(".pdf").is_file()):
                        self.archive_warnings.append(f"{record['number']}: falta parte del original. Se incluye la versión vigente.")
                else:
                    if (path.parent / ".pendiente").exists() or (path.parent / "versiones").is_dir():
                        raise ValueError("Publicación sin confirmar o sin registro de su versión vigente. Revisa la copia de seguridad.")
                    record = self.read_final(path)
                    totals = invoice_totals(record)
                    self.business.publish_invoice(record["_document_id"], 1, path.parent.name,
                        totals["gross"], totals["advances"], record.get("advance_date"), lambda: None, importing=True)
                if budget_id is None or record["budget_id"] == budget_id:
                    records.append(record)
            except (OSError, ValueError) as exc:
                errors.append(f"{document_id} · {exc}")
        records.sort(key=lambda row: row["created_at"], reverse=True)
        return records, errors

    def pdf_path(self, invoice):
        root = self.directory / "facturas" / invoice_folder(invoice["number"])
        revision = invoice.get("_revision", 1)
        return (root if revision == 1 else root / "versiones" / f"v{revision:04d}") / "factura.pdf"

    def versions(self, invoice):
        root = self.directory / "facturas" / invoice_folder(invoice["number"])
        active = self.business.document(root.name)
        paths = [root / "factura.json"] if (root / "factura.json").is_file() and (root / "factura.pdf").is_file() else []
        paths.extend(path for path in sorted((root / "versiones").glob("v*/factura.json"))
                     if active and re.fullmatch(r"v\d{4,}", path.parent.name) and
                     int(path.parent.name[1:]) <= active["revision"] and
                     (int(path.parent.name[1:]) == active["revision"] or not (path.parent / ".pendiente").exists()))
        return [self.read_final(path) for path in paths]

    def edit_invoice(self, invoice):
        """Recupera el borrador de revisión solo si sigue partiendo de la versión activa."""
        draft = self.load_draft(invoice["_document_id"])
        if draft and draft["_revision"] != invoice["_revision"]:
            raise ValueError("Hay un borrador de una versión anterior. Elimínalo desde Borradores antes de editar la vigente.")
        candidate = draft or copy.deepcopy(invoice)
        if not draft and Decimal(candidate["advances"]):
            receipt = next((row for row in self.business.receipts(invoice["_document_id"]) if row["kind"] == "advance"), None)
            if receipt:
                candidate["advance_date"] = receipt["paid_on"]
        return candidate

    def duplicate_invoice(self, invoice):
        candidate = copy.deepcopy(invoice)
        for key in ("_document_id", "_revision", "_draft_stamp", "created_at", "pdf_sha256", "advance_date"):
            candidate.pop(key, None)
        candidate["advances"] = "0.00"
        candidate["number"] = self.suggested_number(company_config(self.project_root))
        candidate["date"] = date.today().isoformat()
        candidate["shipping_date"] = candidate["date"]
        term = max(0, (date.fromisoformat(invoice["due_date"]) - date.fromisoformat(invoice["date"])).days)
        candidate["due_date"] = (date.today()+timedelta(days=term)).isoformat()
        return normalize_invoice(candidate)
