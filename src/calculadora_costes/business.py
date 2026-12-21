"""Registro local de clientes, versiones de factura, cobros y gastos en céntimos."""

import calendar
import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from .calculator import money, parse_decimal

DOCUMENT_PATTERN = re.compile(r"Factura_[A-Z0-9_-]+_[0-9a-f]{10}")
CATEGORIES = ("Empleados", "Luz", "Agua", "Limpieza", "Alquiler", "Otros")
CONTACT_FIELDS = ("name", "nif", "address", "code", "email", "phone", "payment_days", "payment_method", "active")


def nif_key(value):
    """Compara sin los separadores habituales y conserva el original para imprimir."""
    return re.sub(r"[\s.\-/]", "", value).casefold()


def search_key(value):
    value = unicodedata.normalize("NFD", value.casefold())
    return "".join(c for c in value if c.isalnum())


def cents(value):
    number = parse_decimal(value)
    if number < 0 or money(number) != number or number > Decimal("1000000000000"):
        raise ValueError("El importe debe ser positivo o cero y tener como máximo dos decimales.")
    return int(number * 100)


def euros(value):
    return Decimal(value) / 100


def valid_date(value, *, actual=False):
    try:
        result = date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError("La fecha no es válida.") from exc
    if actual and result > date.today():
        raise ValueError("Un cobro o pago realizado no puede tener una fecha futura.")
    return result.isoformat()


def month_start(value):
    return date.fromisoformat(str(value)[:7] + "-01")


def next_month(value):
    return date(value.year + (value.month == 12), value.month % 12 + 1, 1)


def month_end(value):
    return date(value.year, value.month, calendar.monthrange(value.year, value.month)[1])


def text(value, name, limit, *, required=False):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"Revisa {name}: máximo {limit} caracteres.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"Completa {name}.")
    return value


def normalize_contact(value):
    result = {key: text(value.get(key, ""), caption, limit, required=key == "name")
              for key, caption, limit in (("name", "la empresa cliente", 160), ("nif", "el CIF/NIF", 35),
                  ("address", "la dirección", 600), ("code", "el código", 35), ("email", "el email", 160),
                  ("phone", "el teléfono", 40))}
    if result["nif"] and not any(c.isalnum() for c in result["nif"]):
        raise ValueError("Revisa el CIF/NIF. Déjalo vacío si no lo conoces.")
    days = value.get("payment_days", 60)
    if isinstance(days, bool) or not isinstance(days, int) or not 0 <= days <= 730:
        raise ValueError("El plazo de pago debe ser un número de días entre 0 y 730.")
    result.update(payment_days=days, payment_method=text(value.get("payment_method", "Transferencia"), "la forma de pago", 100),
                  active=bool(value.get("active", True)))
    return result


class BusinessStore:
    """Una base SQLite local; los documentos PDF siguen siendo archivos recuperables."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "gestion.sqlite3"
        with self.connection() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
                raise ValueError("La base de gestión pertenece a otra versión. Usa la aplicación que la creó.")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS contacts (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, nif TEXT NOT NULL, address TEXT NOT NULL,
                    code TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
                    payment_days INTEGER NOT NULL, payment_method TEXT NOT NULL, active INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS contact_sources (
                    contact_id TEXT PRIMARY KEY REFERENCES contacts(id),
                    erp_id TEXT UNIQUE, extra TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, revision INTEGER NOT NULL, relative_path TEXT NOT NULL,
                    gross INTEGER NOT NULL, advances INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS receipts (
                    id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id),
                    amount INTEGER NOT NULL CHECK(amount>0), paid_on TEXT, kind TEXT NOT NULL, note TEXT NOT NULL);
                CREATE UNIQUE INDEX IF NOT EXISTS one_advance ON receipts(document_id) WHERE kind='advance';
                CREATE TABLE IF NOT EXISTS expense_templates (
                    id TEXT PRIMARY KEY, description TEXT NOT NULL, category TEXT NOT NULL, supplier TEXT NOT NULL,
                    base INTEGER NOT NULL, vat TEXT NOT NULL, start_month TEXT NOT NULL, end_month TEXT,
                    due_day INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS expenses (
                    id TEXT PRIMARY KEY, template_id TEXT REFERENCES expense_templates(id), period TEXT NOT NULL,
                    issued_on TEXT NOT NULL, due_on TEXT NOT NULL, description TEXT NOT NULL, category TEXT NOT NULL,
                    supplier TEXT NOT NULL, base INTEGER NOT NULL, vat TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(template_id,period));
                CREATE TABLE IF NOT EXISTS expense_payments (
                    id TEXT PRIMARY KEY, expense_id TEXT NOT NULL REFERENCES expenses(id),
                    amount INTEGER NOT NULL CHECK(amount>0), paid_on TEXT NOT NULL, note TEXT NOT NULL);
                PRAGMA user_version=1;
            """)

    @contextmanager
    def connection(self, *, write=False):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def read_contacts(db, *, active_only=False, contact_id=None):
        sql = ("SELECT c.*, COALESCE(s.erp_id,'') AS erp_id, COALESCE(s.extra,'{}') AS extra "
               "FROM contacts c LEFT JOIN contact_sources s ON s.contact_id=c.id ")
        if contact_id is not None:
            sql += "WHERE c.id=? "
        elif active_only:
            sql += "WHERE c.active=1 "
        rows = db.execute(sql + "ORDER BY c.name COLLATE NOCASE, c.id", (contact_id,) if contact_id is not None else ())
        return [dict(row, extra=json.loads(row["extra"])) for row in rows]

    def contacts(self, *, active_only=False):
        with self.connection() as db:
            return self.read_contacts(db, active_only=active_only)

    def contact_choices(self):
        with self.connection() as db:
            return db.execute("SELECT c.id, c.name, c.code, c.nif, COALESCE(s.erp_id,''), c.active FROM contacts c "
                              "LEFT JOIN contact_sources s ON s.contact_id=c.id "
                              "ORDER BY c.name COLLATE NOCASE, c.id").fetchall()

    def contact(self, contact_id):
        if not contact_id:
            return None
        with self.connection() as db:
            return next(iter(self.read_contacts(db, contact_id=contact_id)), None)

    @staticmethod
    def write_contact(db, value, contact_id):
        if not re.fullmatch(r"[0-9a-f]{32}", contact_id):
            raise ValueError("Identificador de cliente no válido.")
        db.execute("INSERT INTO contacts VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET " +
                   ",".join(f"{key}=excluded.{key}" for key in CONTACT_FIELDS),
                   (contact_id, *(value[key] for key in CONTACT_FIELDS)))

    def save_contact(self, value, contact_id=None):
        value = normalize_contact(value)
        contact_id = contact_id or uuid4().hex
        with self.connection(write=True) as db:
            db.create_function("nif_key", 1, nif_key)
            if value["nif"] and db.execute("SELECT 1 FROM contacts WHERE nif_key(nif)=? AND id<>? LIMIT 1",
                                           (nif_key(value["nif"]), contact_id)).fetchone():
                raise ValueError("Ya existe un cliente con ese CIF/NIF. Abre su ficha en Clientes.")
            if value["code"] and db.execute("SELECT 1 FROM contacts WHERE code=? COLLATE NOCASE AND id<>? LIMIT 1",
                                            (value["code"], contact_id)).fetchone():
                raise ValueError("Ya existe un cliente con ese código. Comprueba su ficha en Clientes.")
            self.write_contact(db, value, contact_id)
        return self.contact(contact_id)

    def document(self, document_id):
        with self.connection() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        return dict(row) if row else None

    def publish_invoice(self, document_id, revision, relative_path, gross, advance, advance_date, publish, *, expected_revision=0, importing=False):
        """Bloquea edición/cobros, publica archivos y cambia la versión activa en una transacción."""
        if not DOCUMENT_PATTERN.fullmatch(document_id):
            raise ValueError("Identificador de factura no válido.")
        gross, advance = cents(gross), cents(advance)
        if advance > gross:
            raise ValueError("El anticipo no puede superar la factura.")
        if advance_date:
            advance_date = valid_date(advance_date, actual=True)
        with self.connection(write=True) as db:
            current = db.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
            if (current["revision"] if current else 0) != expected_revision:
                raise ValueError("Esta factura tiene una versión más reciente. Cierra el editor y vuelve a abrirla.")
            regular = db.execute("SELECT COALESCE(SUM(amount),0) FROM receipts WHERE document_id=? AND kind='receipt'", (document_id,)).fetchone()[0]
            previous = db.execute("SELECT * FROM receipts WHERE document_id=? AND kind='advance'", (document_id,)).fetchone()
            if regular + advance > gross:
                raise ValueError("El nuevo total es inferior a lo ya cobrado. Corrige los cobros antes de rehacer la factura.")
            if advance and not advance_date and not importing:
                if previous and previous["amount"] == advance:
                    advance_date = previous["paid_on"]
                if not advance_date:
                    raise ValueError("Indica la fecha del anticipo en el editor para incluirlo en el mes de cobro.")
            db.execute("INSERT INTO documents VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                       "revision=excluded.revision,relative_path=excluded.relative_path,gross=excluded.gross,advances=excluded.advances",
                       (document_id, revision, relative_path, gross, advance))
            db.execute("DELETE FROM receipts WHERE document_id=? AND kind='advance'", (document_id,))
            if advance:
                db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?)", (previous["id"] if previous else uuid4().hex,
                           document_id, advance, advance_date, "advance", previous["note"] if previous else "Anticipo reflejado en factura"))
            # Cualquier error de SQL debe ocurrir antes de hacer visibles el PDF y el JSON.
            publish()

    def receipts(self, document_id=None):
        with self.connection() as db:
            rows = db.execute("SELECT * FROM receipts" + (" WHERE document_id=?" if document_id else "") +
                              " ORDER BY paid_on,id", (document_id,) if document_id else ()).fetchall()
        return [dict(row) for row in rows]

    def save_receipt(self, document_id, amount, paid_on, note="", receipt_id=None):
        amount, paid_on = cents(amount), valid_date(paid_on, actual=True)
        if not amount:
            raise ValueError("Introduce un cobro mayor que cero.")
        note = text(note, "la nota", 500)
        with self.connection(write=True) as db:
            document = db.execute("SELECT gross FROM documents WHERE id=?", (document_id,)).fetchone()
            if not document:
                raise ValueError("La factura no está registrada.")
            previous = db.execute("SELECT * FROM receipts WHERE id=?", (receipt_id,)).fetchone() if receipt_id else None
            if receipt_id and (not previous or previous["document_id"] != document_id):
                raise ValueError("El cobro no pertenece a esta factura.")
            if previous and previous["kind"] == "advance":
                if amount != previous["amount"]:
                    raise ValueError("Edita la factura para modificar el importe de su anticipo.")
            total = db.execute("SELECT COALESCE(SUM(amount),0) FROM receipts WHERE document_id=? AND id<>?",
                               (document_id, receipt_id or "")).fetchone()[0]
            if total + amount > document["gross"]:
                raise ValueError("El cobro supera lo pendiente de esta factura.")
            receipt_id = receipt_id or uuid4().hex
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                       "amount=excluded.amount,paid_on=excluded.paid_on,note=excluded.note",
                       (receipt_id, document_id, amount, paid_on, previous["kind"] if previous else "receipt", note))
        return receipt_id

    def remove_receipt(self, receipt_id):
        with self.connection(write=True) as db:
            entry = db.execute("SELECT kind FROM receipts WHERE id=?", (receipt_id,)).fetchone()
            if entry and entry["kind"] == "advance":
                raise ValueError("El anticipo aparece en el PDF. Edita la factura para modificarlo; aquí puedes corregir su fecha.")
            db.execute("DELETE FROM receipts WHERE id=?", (receipt_id,))

    def payment_state(self, invoice, *, as_of=None, receipts=None):
        """Deuda a una fecha; anticipos antiguos sin fecha reducen deuda pero no inventan caja."""
        from .invoice import invoice_totals, invoice_folder
        cutoff = (as_of or date.today()).isoformat()
        document_id = invoice.get("_document_id", invoice_folder(invoice["number"]))
        collected = sum((euros(row["amount"]) for row in (self.receipts(document_id) if receipts is None else receipts)
                         if not row["paid_on"] or row["paid_on"] <= cutoff), Decimal(0))
        gross = invoice_totals(invoice)["gross"]
        outstanding = gross - collected
        status = "Pagada" if outstanding == 0 else "Vencida" if invoice["due_date"] < cutoff else "Parcial" if collected else "Pendiente"
        return {"collected": collected, "outstanding": outstanding, "status": status,
                "overdue": outstanding > 0 and invoice["due_date"] < cutoff}

    @staticmethod
    def _expense_values(value):
        description = text(value.get("description", ""), "el concepto del gasto", 300, required=True)
        category = value.get("category", "Otros")
        if category not in CATEGORIES:
            raise ValueError("Selecciona una categoría de gasto.")
        base = cents(value.get("base", "0"))
        vat = parse_decimal(value.get("vat", "0"))
        if not base or not 0 <= vat <= 100 or vat != vat.quantize(Decimal("0.01")):
            raise ValueError("El gasto debe ser mayor que cero y el IVA estar entre 0 y 100 % (dos decimales).")
        return description, category, text(value.get("supplier", ""), "el proveedor del gasto", 160), base, str(vat)

    def save_expense(self, value, expense_id=None):
        description, category, supplier, base, vat = self._expense_values(value)
        issued, due = valid_date(value["issued_on"]), valid_date(value["due_on"])
        period = month_start(value.get("period", issued)).isoformat()[:7]
        expense_id = expense_id or uuid4().hex
        with self.connection(write=True) as db:
            old = db.execute("SELECT * FROM expenses WHERE id=?", (expense_id,)).fetchone()
            if old and old["archived"]:
                raise ValueError("El gasto está archivado.")
            paid = db.execute("SELECT COALESCE(SUM(amount),0) FROM expense_payments WHERE expense_id=?", (expense_id,)).fetchone()[0]
            gross = base + cents(money(euros(base) * Decimal(vat) / 100))
            if gross < paid:
                raise ValueError("El nuevo gasto es inferior a lo ya pagado. Corrige sus pagos antes de editarlo.")
            db.execute("INSERT INTO expenses VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                       "period=excluded.period,issued_on=excluded.issued_on,due_on=excluded.due_on,description=excluded.description,"
                       "category=excluded.category,supplier=excluded.supplier,base=excluded.base,vat=excluded.vat",
                       (expense_id, old["template_id"] if old else None, period, issued, due, description, category, supplier, base, vat, 0))
        return expense_id

    def add_monthly_expense(self, value, start, end=None):
        values = self._expense_values(value)
        start = month_start(start).isoformat()[:7]
        end = month_start(end).isoformat()[:7] if end else None
        due_day = int(value.get("due_day", 1))
        if not 1 <= due_day <= 31 or (end and end < start):
            raise ValueError("Revisa el día de vencimiento o los meses de inicio y fin.")
        template_id = uuid4().hex
        with self.connection(write=True) as db:
            db.execute("INSERT INTO expense_templates VALUES (?,?,?,?,?,?,?,?,?)", (template_id, *values, start, end, due_day))
        self.materialize_expenses(month_start(start))
        return template_id

    def materialize_expenses(self, through):
        through = month_start(through)
        with self.connection(write=True) as db:
            for template in db.execute("SELECT * FROM expense_templates").fetchall():
                current = month_start(template["start_month"])
                end = min(through, month_start(template["end_month"])) if template["end_month"] else through
                if (end.year-current.year)*12 + end.month-current.month > 1200:
                    raise ValueError("El rango de gastos mensuales supera cien años.")
                while current <= end:
                    period = current.isoformat()[:7]
                    due = current.replace(day=min(template["due_day"], month_end(current).day)).isoformat()
                    db.execute("INSERT OR IGNORE INTO expenses VALUES (?,?,?,?,?,?,?,?,?,?,0)",
                               (uuid4().hex, template["id"], period, current.isoformat(), due, template["description"],
                                template["category"], template["supplier"], template["base"], template["vat"]))
                    current = next_month(current)

    def stop_monthly_expense(self, template_id, last_month):
        last = month_start(last_month).isoformat()[:7]
        with self.connection(write=True) as db:
            template = db.execute("SELECT * FROM expense_templates WHERE id=?", (template_id,)).fetchone()
            if not template:
                raise ValueError("El gasto mensual no existe.")
            if last < template["start_month"]:
                raise ValueError("El último mes debe ser posterior o igual al inicio.")
            paid = db.execute("SELECT 1 FROM expenses e JOIN expense_payments p ON p.expense_id=e.id WHERE e.template_id=? AND e.period>? LIMIT 1",
                              (template_id, last)).fetchone()
            if paid:
                raise ValueError("Hay pagos después del mes elegido. Corrígelos antes de detener la repetición.")
            db.execute("UPDATE expense_templates SET end_month=? WHERE id=?", (last, template_id))
            # Se archivan ocurrencias futuras ya mostradas; la clave mensual evita recrearlas al refrescar.
            db.execute("UPDATE expenses SET archived=1 WHERE template_id=? AND period>?", (template_id, last))

    def change_monthly_expense(self, template_id, value, effective):
        """Divide la repetición en dos tramos; no reescribe meses anteriores ni sus pagos."""
        values = self._expense_values(value)
        start = month_start(effective)
        previous = date(start.year-(start.month == 1), (start.month-2) % 12+1, 1).isoformat()[:7]
        new_id = uuid4().hex
        day = int(value.get("due_day", 1))
        if not 1 <= day <= 31:
            raise ValueError("El día de vencimiento debe estar entre 1 y 31.")
        with self.connection(write=True) as db:
            template = db.execute("SELECT * FROM expense_templates WHERE id=?", (template_id,)).fetchone()
            if not template or start.isoformat()[:7] < template["start_month"] or (template["end_month"] and start.isoformat()[:7] > template["end_month"]):
                raise ValueError("El mes elegido no pertenece a esta repetición.")
            paid = db.execute("SELECT 1 FROM expenses e JOIN expense_payments p ON p.expense_id=e.id WHERE e.template_id=? AND e.period>=? LIMIT 1",
                              (template_id, start.isoformat()[:7])).fetchone()
            if paid:
                raise ValueError("Ya hay pagos desde ese mes. Elige un mes posterior o corrige sus pagos.")
            db.execute("UPDATE expense_templates SET end_month=? WHERE id=?", (previous, template_id))
            db.execute("UPDATE expenses SET archived=1 WHERE template_id=? AND period>=?", (template_id, start.isoformat()[:7]))
            db.execute("INSERT INTO expense_templates VALUES (?,?,?,?,?,?,?,?,?)",
                       (new_id, *values, start.isoformat()[:7], template["end_month"], day))
        self.materialize_expenses(start)
        return new_id

    def expenses(self, through=None):
        if through:
            self.materialize_expenses(through)
        with self.connection() as db:
            rows = db.execute("SELECT * FROM expenses WHERE archived=0 ORDER BY period DESC,due_on,description").fetchall()
            payments = [dict(row) for row in db.execute("SELECT * FROM expense_payments ORDER BY paid_on,id")]
        result = []
        for raw in rows:
            item = dict(raw)
            item["gross"] = item["base"] + cents(money(euros(item["base"]) * Decimal(item["vat"]) / 100))
            item["payments"] = [p for p in payments if p["expense_id"] == item["id"]]
            item["paid"] = sum(p["amount"] for p in item["payments"])
            result.append(item)
        return result

    def pay_expense(self, expense_id, amount, paid_on, note="", payment_id=None):
        amount, paid_on = cents(amount), valid_date(paid_on, actual=True)
        note = text(note, "la nota", 500)
        if not amount:
            raise ValueError("Introduce un pago mayor que cero.")
        with self.connection(write=True) as db:
            expense = db.execute("SELECT * FROM expenses WHERE id=? AND archived=0", (expense_id,)).fetchone()
            if not expense:
                raise ValueError("El gasto no existe.")
            previous = db.execute("SELECT * FROM expense_payments WHERE id=?", (payment_id,)).fetchone() if payment_id else None
            if payment_id and (not previous or previous["expense_id"] != expense_id):
                raise ValueError("El pago no pertenece a este gasto.")
            gross = expense["base"] + cents(money(euros(expense["base"]) * Decimal(expense["vat"]) / 100))
            total = db.execute("SELECT COALESCE(SUM(amount),0) FROM expense_payments WHERE expense_id=? AND id<>?",
                               (expense_id, payment_id or "")).fetchone()[0]
            if total + amount > gross:
                raise ValueError("El pago supera lo pendiente del gasto.")
            payment_id = payment_id or uuid4().hex
            db.execute("INSERT INTO expense_payments VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET amount=excluded.amount,paid_on=excluded.paid_on,note=excluded.note",
                       (payment_id, expense_id, amount, paid_on, note))
        return payment_id

    def remove_expense_payment(self, payment_id):
        with self.connection(write=True) as db:
            db.execute("DELETE FROM expense_payments WHERE id=?", (payment_id,))

    def archive_expense(self, expense_id):
        with self.connection(write=True) as db:
            paid = db.execute("SELECT 1 FROM expense_payments WHERE expense_id=?", (expense_id,)).fetchone()
            if paid:
                raise ValueError("Corrige los pagos antes de archivar el gasto.")
            db.execute("UPDATE expenses SET archived=1 WHERE id=?", (expense_id,))
