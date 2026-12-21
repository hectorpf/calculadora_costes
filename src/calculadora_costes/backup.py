"""Copias locales verificadas. No se incluyen otras copias ni archivos de entrada del ERP."""

import os
import sqlite3
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

DATA_FOLDERS = {
    "presupuestos": {".json"}, "resumenes": {".html"}, "ofertas": {".pdf"},
    "borradores_factura": {".json"}, "facturas": {".pdf", ".json"},
}


def document_path(path):
    if len(path.parts) < 2:
        return False
    folder = path.parts[0]
    return (path.suffix.casefold() in DATA_FOLDERS.get(folder, ())
            or (folder == "facturas" and path.name == ".pendiente"))


def create_backup(business, folder, catalog=None):
    """El llamante mantiene BEGIN IMMEDIATE para que no cambien los documentos durante la copia."""
    folder = Path(folder)
    if any(folder.resolve().is_relative_to((business.directory / d).resolve()) for d in DATA_FOLDERS):
        raise ValueError("Elige una carpeta fuera de los documentos de la aplicación.")
    folder.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("BJC-%Y%m%d-%H%M%S-%f.zip")
    destination = folder / name
    root = business.directory
    with tempfile.TemporaryDirectory(dir=folder, prefix=".copia-") as work:
        snapshot = Path(work) / "gestion.sqlite3"
        target = sqlite3.connect(snapshot)
        try:
            with business.connection() as source:
                source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("No se pudo verificar la base de datos. Se ha cancelado la copia.")
        finally:
            target.close()
        archive = Path(work) / "datos.zip"
        with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=3) as output:
            output.write(snapshot, snapshot.name)
            for directory in DATA_FOLDERS:
                for path in (root / directory).rglob("*"):
                    relative = path.relative_to(root)
                    if (not document_path(relative) or any(part.startswith(".factura-") for part in relative.parts)
                            or not path.is_file()):
                        continue
                    if not path.resolve().is_relative_to(root.resolve()) or path.resolve().is_relative_to(Path(work).resolve()):
                        raise ValueError("Elige como destino una carpeta fuera de los documentos de la aplicación.")
                    output.write(path, relative.as_posix())
            for name in ("preferencias.json", "presupuesto_en_curso.json"):
                if (root / name).is_file():
                    output.write(root / name, name)
            if catalog is not None:
                output.write(catalog, "tarifas/" + Path(catalog).name)
        with ZipFile(archive) as check:
            if check.testzip() is not None:
                raise ValueError("La copia no se pudo verificar. Elige otra carpeta.")
        os.rename(archive, destination)
    return destination


def empty_installation(business):
    """Solo una carpeta recién creada por la aplicación puede recibir una recuperación."""
    if set(business.directory.iterdir()) != {business.path}:
        return False
    with business.connection() as db:
        return not any(db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in (
            "contacts", "contact_sources", "documents", "receipts", "expense_templates", "expenses", "expense_payments"))


def restore_backup(archive, business, project_root):
    """Verifica en una carpeta nueva. Nunca mezcla los datos con una instalación en uso."""
    from .catalog import load_catalog
    from .invoice import InvoiceStore
    from .storage import BudgetStore, write_json

    root = business.directory.resolve()
    if not empty_installation(business):
        raise ValueError("Este equipo ya tiene datos. La recuperación requiere una instalación vacía.")
    other = root.with_name(root.name + "-anterior-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".recuperar-") as work:
        staging = Path(work) / "datos"
        staging.mkdir()
        with ZipFile(archive) as source:
            names = set()
            reserved = getattr(os.path, "isreserved", lambda part: Path(part).is_reserved())
            if sum(f.file_size for f in source.infolist()) > shutil.disk_usage(work).free:
                raise ValueError("No hay espacio suficiente para recuperar esta copia.")
            for item in source.infolist():
                name = item.filename
                parts = name.split("/")
                if ("\\" in name or ":" in name or any(p in {"", ".", ".."} or p.endswith((" ", "."))
                        or reserved(p) for p in parts) or name.casefold() in names):
                    raise ValueError("La copia contiene rutas no válidas o repetidas.")
                names.add(name.casefold())
                relative = Path(*parts)
                path = staging / relative
                if name == "preferencias.json":
                    continue  # La ruta anterior del Excel pertenece al ordenador de origen.
                if (name not in ("gestion.sqlite3", "presupuesto_en_curso.json") and not document_path(relative)
                        and not (len(parts) == 2 and parts[0] == "tarifas" and path.suffix.casefold() == ".xlsx")):
                    raise ValueError("La copia contiene un archivo que no pertenece a la aplicación.")
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.open(item) as src, path.open("xb") as dst:
                    shutil.copyfileobj(src, dst)

        db_path = staging / "gestion.sqlite3"
        if not db_path.is_file():
            raise ValueError("Falta la base de datos de gestión.")
        db = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if (db.execute("PRAGMA user_version").fetchone()[0] != 1
                    or not {"contacts", "documents", "receipts", "expenses", "expense_templates", "expense_payments"} <= tables
                    or db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger', 'view')").fetchone()
                    or db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
                    or db.execute("PRAGMA foreign_key_check").fetchone()):
                raise ValueError("La base de datos está dañada o pertenece a otra versión.")
        finally:
            db.close()

        invoices = InvoiceStore(staging, project_root)
        budgets, bad_budgets = BudgetStore(staging).list_records()
        documents, bad_invoices = invoices.list_records()
        if bad_budgets or bad_invoices or invoices.archive_warnings:
            raise ValueError("Hay presupuestos o facturas incompletos. Conserva el ZIP y prueba otra copia.")
        if "preferencias.json" in names:
            catalogs = list((staging / "tarifas").glob("*.xlsx"))
            if len(catalogs) != 1:
                raise ValueError("Falta el Excel de tarifas elegido en el equipo de origen.")
            load_catalog(catalogs[0])
            write_json(staging / "preferencias.json", {"catalog_path": str(root / "tarifas" / catalogs[0].name)})
        counts = len(invoices.business.contacts()), len(budgets), len(documents)
        if not empty_installation(business):
            raise ValueError("Los datos han cambiado mientras se leía la copia. No se ha aplicado.")
        # La base inicial se conserva aparte. Ambos cambios de nombre ocurren en el mismo volumen.
        root.rename(other)
        try:
            staging.rename(root)
        except OSError:
            other.rename(root)
            raise
        return counts
