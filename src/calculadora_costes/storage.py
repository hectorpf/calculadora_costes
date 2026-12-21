import json
import os
import re
import tempfile
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from .calculator import calculate_budget, parse_decimal
from .models import BudgetLine, Product

ID_PATTERN = re.compile(r"P-\d{8}-[A-F0-9]{8}")


def write_json(path: Path, payload):
    """Escritura atómica: conserva el archivo previo si la escritura falla."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2, default=str)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def lines_from_record(record):
    lines = []
    for row in record["lines"]:
        fields = dict(row["product"])
        for key in ("code", "name", "category", "unit", "notes"):
            if not isinstance(fields.get(key, ""), str):
                raise ValueError("Los datos del servicio guardado no son válidos.")
        if not fields.get("code", "").strip() or not fields.get("name", "").strip():
            raise ValueError("El servicio guardado necesita código y nombre.")
        fields["fixed_cost"] = parse_decimal(fields["fixed_cost"], field_name="coste fijo guardado")
        fields["unit_cost"] = parse_decimal(fields["unit_cost"], field_name="coste unitario guardado")
        lines.append(BudgetLine(Product(**fields), row["quantity"]))
    return lines


class BudgetStore:
    def __init__(self, directory: Path):
        self.directory = directory

    def save(self, *, customer, title, lines, benefit_percent, mode, contact_id=None, synthetic=True):
        if not customer.strip():
            raise ValueError("Escribe el nombre del cliente antes de guardar.")
        if contact_id is not None and not re.fullmatch(r"[0-9a-f]{32}", contact_id):
            raise ValueError("La empresa seleccionada no es válida.")
        result = calculate_budget(lines, benefit_percent, mode)
        now = datetime.now().astimezone()
        budget_id = f"P-{now:%Y%m%d}-{uuid4().hex[:8].upper()}"
        while (self.directory / "presupuestos" / f"{budget_id}.json").exists():
            budget_id = f"P-{now:%Y%m%d}-{uuid4().hex[:8].upper()}"
        record = {
            "schema_version": 1, "id": budget_id,
            "created_at": now.isoformat(timespec="seconds"),
            "customer": customer.strip(), "title": title.strip() or "Presupuesto",
            "currency": "EUR", "synthetic": bool(synthetic),
            "contact_id": contact_id,
            "benefit_mode": mode, "benefit_percent": str(benefit_percent),
            "lines": [asdict(line) for line in lines], "totals": asdict(result),
        }
        record = json.loads(json.dumps(record, default=str))
        write_json(self.directory / "presupuestos" / f"{record['id']}.json", record)
        return record

    def read(self, path):
        try:
            record = json.loads(path.read_text(encoding="utf-8-sig"))
            if record["schema_version"] != 1 or not ID_PATTERN.fullmatch(record["id"]):
                raise ValueError("Formato de presupuesto no compatible.")
            if record.get("contact_id") is not None and not re.fullmatch(r"[0-9a-f]{32}", record["contact_id"]):
                raise ValueError("La empresa seleccionada no es válida.")
            for key in ("customer", "title", "created_at"):
                if not isinstance(record[key], str) or not record[key].strip():
                    raise ValueError("Datos de presupuesto incompletos.")
            datetime.fromisoformat(record["created_at"])
            if path.stem != record["id"] or not isinstance(record["lines"], list):
                raise ValueError("La identificación o las líneas del presupuesto no son válidas.")
            if record.get("currency") != "EUR" or not record["customer"].strip():
                raise ValueError("Datos de presupuesto incompletos.")
            result = calculate_budget(lines_from_record(record), parse_decimal(record["benefit_percent"]), record["benefit_mode"])
            for key, value in asdict(result).items():
                if Decimal(record["totals"][key]) != value:
                    raise ValueError("Los importes guardados no coinciden con las líneas.")
            return record
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise ValueError(f"No se puede leer {path.name}: {exc}") from exc

    def list_records(self):
        records, errors = [], []
        for path in sorted((self.directory / "presupuestos").glob("*.json"), reverse=True):
            try:
                records.append(self.read(path))
            except (OSError, ValueError) as exc:
                errors.append(str(exc))
        records.sort(key=lambda row: row["created_at"], reverse=True)
        return records, errors
