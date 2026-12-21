"""Lectura y conciliación de clientes de un ERP. La vista previa nunca modifica la base."""

import csv
import io
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from openpyxl import load_workbook

from . import ebp
from .backup import create_backup
from .business import nif_key, normalize_contact, search_key, text

MAX_ROWS, MAX_COLUMNS = 50000, 120
FIELDS = {
    "name": "Nombre o razón social", "nif": "CIF/NIF", "code": "Código de cliente", "erp_id": "Identificador del ERP",
    "address": "Dirección", "postal": "Código postal", "city": "Localidad", "province": "Provincia",
    "country": "País", "email": "Correo electrónico", "phone": "Teléfono", "payment_method": "Forma de pago",
    "payment_days": "Plazo en días", "active": "Activo", "address2": "Dirección · línea 2",
    "address3": "Dirección · línea 3", "address4": "Dirección · línea 4",
    "ebp_state": "Estado en EBP", "ebp_block": "Bloqueado en EBP", "ebp_kind": "Tipo de tercero en EBP",
    "ebp_deleted": "Eliminado en EBP", "extra": "Guardar como dato adicional", "skip": "No importar",
}
ALIASES = {
    "name": ("nombre", "empresa", "razon social", "cliente", "nombre cliente", "nombre fiscal", "razon social cliente"),
    "nif": ("nif", "cif", "nifcif", "documento fiscal", "nif cliente", "dni", "vat"),
    "code": ("codigo", "codigo cliente", "codcli", "cod cliente", "codclie", "numero cliente"),
    "erp_id": ("id erp", "id cliente", "id origen", "id externo"),
    "address": ("domicilio", "domicilio fiscal", "direccion fiscal", "direccion1", "direccion completa"),
    "postal": ("cp", "cod postal", "zip", "postal code"), "city": ("poblacion", "municipio", "ciudad"),
    "email": ("correo", "email", "e-mail", "mail", "email facturacion"),
    "phone": ("telefono1", "tel", "tlf", "movil", "telefono cliente"),
    "payment_method": ("forma pago", "metodo de pago", "fpago"),
    "payment_days": ("plazo pago", "dias pago", "dias", "dias de pago", "plazo de pago", "vencimiento dias"),
    "active": ("activa", "disponible", "activo si no"),
}
LOOKUP = {search_key(title): key for key, label in FIELDS.items() if key not in ("extra", "skip")
          for title in (key, label, *ALIASES.get(key, ()))}


@dataclass
class Source:
    headers: list[str]
    rows: list[tuple[int, list[str]]]
    sheets: tuple[str, ...] = ()
    sheet: str = ""
    related: dict = field(default_factory=dict)
    origin: str = ""

    @property
    def from_ebp(self):
        return self.origin == "EBP" or ebp.recognize(self.headers)

    def guess(self, use_ebp=None):
        use_ebp = self.from_ebp if use_ebp is None else use_ebp
        captions = [search_key(header) for header in self.headers]
        fields = ["extra"] * len(captions)
        used = set()
        # Una dirección genérica nunca debe desplazar a la de facturación por aparecer antes.
        for lookup in ([ebp.LOOKUP, LOOKUP] if use_ebp else [LOOKUP]):
            for i, caption in enumerate(captions):
                key = lookup.get(caption)
                if key and key not in used and fields[i] == "extra":
                    fields[i] = key
                    used.add(key)
        return fields


def _value(value):
    if value is None:
        return ""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Hay un número no válido en el archivo de clientes.")
    if not isinstance(value, (str, int, float)):
        raise ValueError("Usa una fila por cliente, con un dato sencillo en cada columna.")
    result = str(value).strip()
    if "\x00" in result or len(result) > 4000 or re.search(r"[\ud800-\udfff]", result):
        raise ValueError("Hay una celda con caracteres no válidos o más de 4.000 caracteres.")
    return result


def _table(data):
    headers, rows = [], []
    for number, row in data:
        if len(row) > MAX_COLUMNS:
            raise ValueError(f"Hay más de {MAX_COLUMNS} columnas. Separa los datos de clientes en otra hoja.")
        values = [_value(v) for v in row]
        if not any(values):
            continue
        if not headers:
            while not values[-1]:
                values.pop()
            headers = values
            if any(not name or len(name) > 130 for name in headers) or len({h.casefold() for h in headers}) != len(headers):
                raise ValueError("La primera fila necesita un nombre distinto para cada columna, sin huecos.")
            continue
        if any(values[len(headers):]):
            raise ValueError(f"Fila {number}. Hay datos sin encabezado. Revisa las columnas del archivo.")
        if len(rows) >= MAX_ROWS:
            raise ValueError("El archivo supera 50.000 clientes. Sepáralo en varios archivos.")
        rows.append((number, (values + [""] * (len(headers)-len(values)))[:len(headers)]))
    if not rows:
        raise ValueError("No hay clientes. Revisa que la primera fila sean títulos y haya datos debajo.")
    return Source(headers, rows)


def _excel_cell(cell):
    if cell.data_type in ("f", "e"):
        raise ValueError(f"En {cell.coordinate} hay una fórmula o un error. Pega solo valores en una copia del Excel.")
    value = cell.value
    if isinstance(value, (float, int)) and not isinstance(value, bool) and int(value) == value:
        if abs(value) >= 10**15:
            raise ValueError(f"Revisa {cell.coordinate}. Guarda los identificadores largos como texto.")
        pattern = cell.number_format or ""
        return str(int(value)).zfill(len(pattern)) if re.fullmatch("0{1,35}", pattern) else str(int(value))
    return value


def _excel(path, sheet, available):
    try:
        with ZipFile(path) as archive:
            if sum(item.file_size for item in archive.infolist()) > 180 * 1024**2:
                raise ValueError("El Excel es demasiado grande. Guarda solo la hoja de clientes.")
        workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        try:
            sheets = tuple(s.title for s in workbook.worksheets if s.sheet_state == "visible")
            if not sheets:
                raise ValueError("No hay hojas visibles en el libro.")
            if available is not None:
                available.extend(sheets)
            chosen = sheet or next((s for s in sheets if search_key(s) in ("clientes", "customers")), sheets[0])
            if chosen not in sheets:
                raise ValueError("Elige una hoja de clientes disponible.")
            tab = workbook[chosen]
            if (tab.max_column or 0) > MAX_COLUMNS or (tab.max_row or 0) > MAX_ROWS + 1:
                raise ValueError("El Excel supera 50.000 filas de datos o 120 columnas. Guarda solo las celdas con datos.")
            data = _table((n, [_excel_cell(c) for c in row]) for n, row in enumerate(tab.iter_rows(), 1))
            data.sheets, data.sheet = sheets, chosen
            return data
        finally:
            workbook.close()
    except (ValueError, OSError):
        raise
    except Exception as exc:
        raise ValueError("No se puede leer el libro. Abre una copia en Excel y guárdala como .xlsx.") from exc


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("El archivo del ERP contiene campos repetidos. Revisa el origen.")
    return result


def _json_table(rows):
    if not isinstance(rows, list) or not rows or len(rows) > MAX_ROWS or not all(isinstance(r, dict) and r for r in rows):
        raise ValueError("El lote debe contener de 1 a 50.000 fichas de clientes.")
    headers = list(dict.fromkeys(k for r in rows for k in r))
    if len(headers) > MAX_COLUMNS or any(k.strip() != k for k in headers):
        raise ValueError("Revisa los nombres de los campos del ERP y el límite de 120 columnas.")
    if any(not any(_value(v) for v in r.values()) for r in rows):
        raise ValueError("El lote contiene una ficha vacía. Revisa los datos del ERP.")
    return _table(enumerate([headers] + [[r.get(k) for k in headers] for r in rows], 1))


def read_source(path, sheet=None, *, available_sheets=None):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 32*1024**2:
        raise ValueError("Elige un archivo de clientes de hasta 32 MB.")
    ext = path.suffix.casefold()
    if ext == ".xlsx":
        return _excel(path, sheet, available_sheets)
    if ext == ".json":
        try:
            batch = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_pairs)
        except (json.JSONDecodeError, UnicodeError, RecursionError) as exc:
            raise ValueError("El archivo del ERP no contiene un lote de clientes válido.") from exc
        if not isinstance(batch, dict) or type(batch.get("version")) is not int or batch.get("version") != 1:
            raise ValueError("Se necesita un lote de clientes del ERP en versión 1.")
        source = _json_table(batch.get("clientes"))
        source.origin = str(batch.get("origen", "")).strip().upper()
        for key in ("direcciones", "contactos"):
            if key in batch and batch[key] != []:
                source.related[key.capitalize()] = _json_table(batch[key])
                source.origin = "EBP"
        return source
    if ext not in (".csv", ".tsv", ".txt"):
        raise ValueError("Elige Excel (.xlsx), un listado (.csv o .tsv) o un lote del ERP (.json).")
    raw = path.read_bytes()
    try:
        content = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    except UnicodeError:
        content = raw.decode("cp1252")
    first = next((line for line in content.splitlines() if line.strip()), "").strip(" \r")
    if re.fullmatch(r"sep=[;,\t|]", first, re.I):
        lines = content.splitlines(keepends=True)
        start = next(i for i, line in enumerate(lines) if line.strip(" \r\n") == first) + 2
        separator, content = first[-1], "".join(lines[start-1:])
    else:
        separator = max((";", ",", "\t", "|"), key=lambda c: len(next(csv.reader([first], delimiter=c))))
        start = 1
    try:
        reader = csv.reader(io.StringIO(content, newline=""), delimiter=separator, strict=True)
        return _table(enumerate(reader, start))
    except csv.Error as exc:
        raise ValueError(f"Revisa las comillas y las columnas cerca de la fila {reader.line_num}.") from exc


def read_ebp_folder(folder, sheet=None, *, available_sheets=None):
    """Un único listado principal y anexos opcionales, todos dentro de la carpeta configurada."""
    folder = Path(folder).resolve(strict=True)
    files = [p for p in folder.iterdir() if p.suffix.lower() in (".xlsx", ".csv", ".txt", ".tsv", ".json")]

    def matching(name):
        matches = [p for p in files if p.stem.casefold() == name.casefold()]
        if len(matches) > 1:
            raise ValueError(f"Hay varios listados de {name}. Deja un solo fichero con ese nombre.")
        if matches and (not matches[0].is_file() or matches[0].resolve().parent != folder):
            raise ValueError("Los listados deben estar dentro de la carpeta de EBP.")
        return matches[0] if matches else None

    clients = matching("Clientes")
    if not clients:
        raise ValueError("Falta Clientes.csv, Clientes.txt, Clientes.xlsx o Clientes.json en la carpeta de EBP.")
    source = read_source(clients, sheet, available_sheets=available_sheets)
    source.origin = "EBP"
    for label in ("Direcciones", "Contactos"):
        path = matching(label)
        if path:
            if label in source.related or path.suffix.casefold() == ".json":
                raise ValueError(f"Revisa {label}. Usa un solo fichero auxiliar CSV, TXT o Excel por listado.")
            source.related[label] = read_source(path)
    return source


@dataclass
class Entry:
    row: int
    values: dict
    status: str
    note: str
    before: dict | None = None

    def included(self, update):
        return self.status == "Nuevo" or (update and self.status == "Cambio")


def _fields(headers, row, mapping):
    values = {key: value for key, value in zip(mapping, row) if value and key not in ("extra", "skip")}
    extra = {h: v for h, v, k in zip(headers, row, mapping) if v and (k == "extra" or k.startswith("ebp_"))}
    if "payment_days" in values:
        days = re.fullmatch(r"(\d{1,3})(?:\s*d[ií]as?)?", values["payment_days"], re.I)
        if not days:
            raise ValueError("El plazo debe ser un número de días entre 0 y 730.")
        values["payment_days"] = int(days[1])
    if "active" in values:
        active = values["active"].casefold()
        if active not in ("s", "si", "sí", "1", "true", "activo", "n", "no", "0", "false", "inactivo"):
            raise ValueError("En Activo utiliza Sí, No, 1 o 0.")
        values["active"] = active in ("s", "si", "sí", "1", "true", "activo")
    state_columns = {k: search_key(h) for h, k in zip(headers, mapping) if k.startswith("ebp_")}
    if state_columns:
        for key in state_columns:
            if key not in values:
                raise ValueError(f"Falta el dato «{FIELDS[key]}». Compruébalo en EBP antes de importar.")
        ebp.apply_state(values, state_columns)
    if "erp_id" in values:
        values["erp_id"] = text(values["erp_id"], "el identificador del ERP", 120)
    if "email" in values and not re.fullmatch(r"[^@\s]+@[^@\s]+", values["email"]):
        raise ValueError("Revisa el correo electrónico.")
    location = " ".join(values.pop(k, "") for k in ("postal", "city")).strip()
    address = [values.get("address", ""), *(values.pop(key, "") for key in ("address2", "address3", "address4")),
               location, values.pop("province", ""), values.pop("country", "")]
    if any(address):
        values["address"] = "\n".join(v for v in address if v)
    if not values.get("name"):
        raise ValueError("Falta el nombre o la razón social.")
    return dict(values, extra=extra)


def _identifiers(values):
    for key in ("erp_id", "nif", "code"):
        value = values.get(key, "")
        if value:
            yield key, nif_key(value) if key == "nif" else value.casefold()


def review(source, mapping, contacts):
    fields = [k for k in mapping if k not in ("extra", "skip")]
    if len(mapping) != len(source.headers) or not set(mapping) <= FIELDS.keys() or "name" not in fields:
        raise ValueError("Indica qué columna contiene el nombre o la razón social.")
    if len(fields) != len(set(fields)):
        raise ValueError("Hay dos columnas para el mismo dato. Elige una y guarda la otra como dato adicional.")
    related = ebp.related_by_code(source, mapping)
    existing = {c["id"]: c for c in contacts}
    known, names = defaultdict(set), set()
    for c in contacts:
        for key in _identifiers(c):
            known[key].add(c["id"])
        names.add(search_key(c["name"]))

    # Cuenta primero para no depender de cuál de dos filas en conflicto aparece antes.
    provided = [{k: v for k, v in zip(mapping, row) if k not in ("skip", "extra")} for _, row in source.rows]
    count = Counter(key for values in provided for key in _identifiers(values))
    all_names = Counter(search_key(v["name"]) for v in provided)
    entries = []
    for (number, row), raw in zip(source.rows, provided):
        try:
            values = _fields(source.headers, row, mapping)
            attached = related.get(values.get("code", "").casefold(), {})
            if attached.keys() & values["extra"].keys():
                raise ValueError("Hay columnas con el mismo nombre que los datos asociados de EBP.")
            values["extra"].update(attached)
            ids = dict(_identifiers(values))
            matches = set()
            for key in ids.items():
                if count[key] > 1:
                    raise ValueError(f"{FIELDS[key[0]]} repetido en el archivo. Revisa las dos fichas.")
                matches.update(known.get(key, ()))
            if len(matches) > 1:
                raise ValueError("Los identificadores corresponden a varios clientes. Comprueba el NIF y el código.")
            old = existing[next(iter(matches))] if matches else None
            name = search_key(values["name"])
            if not name:
                raise ValueError("Revisa el nombre del cliente.")
            if not old and (name in names or (not ids and all_names[name] > 1)):
                raise ValueError("Coincide el nombre sin un identificador común. Revisa la ficha.")
            if old:
                if old["address"] and values.get("address") and old["address"] != values["address"]:
                    partial = not raw.get("address") or any(k in raw and not raw[k] for k in ("postal", "city"))
                    if partial or ("\n" in old["address"] and "\n" not in values["address"] and "city" in raw):
                        raise ValueError("Dirección incompleta. Revisa la calle, el código postal y la localidad.")
                old_ids = dict(_identifiers(old))
                if any(old_ids[k] != ids[k] for k in ids.keys() & old_ids.keys()):
                    raise ValueError("El NIF, el identificador del ERP o el código contradice la ficha guardada.")
                if not ({"erp_id", "nif"} & ids.keys() & old_ids.keys()) and name != search_key(old["name"]):
                    raise ValueError("El código coincide, pero cambia el nombre. Comprueba la identidad del cliente.")
            merged = {**(old or {}), **values}
            normalized = normalize_contact(merged)
            normalized["erp_id"] = merged.get("erp_id", "")
            normalized["extra"] = ebp.merge_extra((old or {}).get("extra", {}), values["extra"])
            if old:
                changes = ["Otros datos" if k == "extra" else FIELDS[k] for k in normalized if normalized[k] != old[k]]
                note = ", ".join(changes) if changes else "La ficha ya está al día."
                entries.append(Entry(number, normalized, "Cambio" if changes else "Sin cambios", note, old))
            else:
                note = "Se creará una ficha." if normalized["active"] else "Se creará como inactivo."
                entries.append(Entry(number, normalized, "Nuevo", note))
        except ValueError as exc:
            entries.append(Entry(number, raw, "Revisar", str(exc)))
    return entries


def apply_import(business, source, mapping, preview, *, update=False, catalog=None):
    """Vuelve a conciliar bajo bloqueo antes de modificar el primer cliente."""
    with business.connection(write=True) as db:
        current = review(source, mapping, business.read_contacts(db))
        if current != preview:
            raise ValueError("Han cambiado las fichas. Vuelve atrás y revisa de nuevo el listado.")
        selected = [entry for entry in current if entry.included(update)]
        if not selected:
            raise ValueError("No hay fichas nuevas ni cambios seleccionados.")
        backup = create_backup(business, business.directory / "copias", catalog)
        for entry in selected:
            cid = entry.before["id"] if entry.before else uuid4().hex
            business.write_contact(db, entry.values, cid)
            db.execute("INSERT INTO contact_sources VALUES (?,?,?) ON CONFLICT(contact_id) DO UPDATE SET "
                       "erp_id=excluded.erp_id, extra=excluded.extra",
                       (cid, entry.values["erp_id"] or None, json.dumps(entry.values["extra"], ensure_ascii=False)))
    return backup
