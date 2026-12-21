"""MCP local opcional. Trabaja sobre exportaciones de EBP y deja la confirmación a la persona."""
import os
import subprocess
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from calculadora_costes.client_import import read_ebp_folder, review

server = MCPServer("BJC EBP", instructions="Revisa listados locales. No se devuelven fichas ni se importan datos sin confirmación en Gestión.")


def folder():
    configured = os.environ.get("BJC_EBP_CARPETA")
    if not configured or not Path(configured).is_absolute():
        raise ValueError("Configura BJC_EBP_CARPETA con la carpeta de exportación.")
    return Path(configured).resolve(strict=True)


@server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def comprobar_exportacion_ebp() -> dict:
    """Comprueba los ficheros locales de EBP. Devuelve cifras del lote, sin cotejar con la agenda."""
    try:
        source = read_ebp_folder(folder())
        entries = review(source, source.guess(), [])
        return {"estado":"leído", "filas":len(entries),
                "para_revisar":sum(e.status == "Revisar" for e in entries),
                "inactivos":sum(e.status == "Nuevo" and not e.values["active"] for e in entries),
                "direcciones":len(source.related["Direcciones"].rows) if "Direcciones" in source.related else 0,
                "contactos":len(source.related["Contactos"].rows) if "Contactos" in source.related else 0}
    except (OSError, ValueError, RuntimeError):
        return {"estado":"Revisa la carpeta, los encabezados y los códigos en el asistente de Gestión."}


@server.tool(annotations=ToolAnnotations(destructive_hint=False, open_world_hint=False))
def abrir_revision_ebp() -> str:
    """Abre la revisión en la aplicación local. La persona deberá comprobar y confirmar las fichas."""
    try:
        directory = folder()
        default = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "BJC Gestion" / "BJC Gestion.exe"
        app = Path(os.environ.get("BJC_GESTION_EXE", default))
        if not app.is_absolute() or app.name.casefold() != "bjc gestion.exe" or not app.is_file():
            return "Comprueba la instalación de BJC Gestión y la ruta BJC_GESTION_EXE."
        subprocess.Popen([str(app), "--revisar-clientes", str(directory)], cwd=app.parent,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Se ha solicitado abrir Gestión. Revisa las columnas y confirma allí las fichas que quieres importar."
    except (ValueError, OSError):
        return "Revisa la carpeta de exportación y la instalación de BJC Gestión."


if __name__ == "__main__":
    server.run(transport="stdio")
