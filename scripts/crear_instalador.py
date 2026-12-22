"""Crea el programa Windows y su instalador por usuario, sin incluir datos de trabajo."""

import os
import sys
import tomllib
from pathlib import Path

from cx_Freeze import Executable, setup
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = ROOT / "dist"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
BUILD = ROOT / "work" / "empaquetado" / VERSION
NAME = "BJC Gestion"
BUILD.mkdir(exist_ok=True, parents=True)
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(SRC))
os.chdir(BUILD)
icon = BUILD / "bjc.ico"
with Image.open(ROOT / "assets/brand/logo.png") as original:
    original.save(icon, format="ICO", sizes=[(i, i) for i in (16, 24, 32, 48, 64, 128, 256)])

resources = ("assets/brand/logo.png", "assets/brand/sello.png", "assets/brand/sello-blanco.png",
             "assets/brand/rotulo-blanco.png", "assets/icons", "assets/glass",
             "config/empresa.json", "data/productos_sinteticos.xlsx",
             "templates/factura_base.pdf", "templates/presupuesto.html.tpl", "docs/Guia-rapida-BJC.pdf")
files = [(str(ROOT / path), path) for path in resources]
files.append((str(SRC / "calculadora_costes" / "theme.qss"), "theme.qss"))
build_options = {
    "build_exe": str(BUILD / "aplicacion"),
    "include_msvcr": True,
    "include_files": files,
    "excludes": ["tkinter", "unittest", "numpy", "pandas", "matplotlib", "IPython"],
    "silent_level": 1,
}
installer = {
    "dist_dir": str(OUT),
    "output_name": f"Instalar-BJC-Gestion-{VERSION}.msi",
    "all_users": False,
    "add_to_path": False,
    "directories": [("DesktopFolder", "TARGETDIR", "."), ("ProgramMenuFolder", "TARGETDIR", ".")],
    "initial_target_dir": r"[LocalAppDataFolder]Programs\BJC Gestion",
    "install_icon": str(icon),
    "launch_on_finish": True,
    "upgrade_code": "{987D616A-C6F8-479F-94EB-82B9FAB345A8}",
    "data": {
        "Shortcut": [("BJCMenu", "ProgramMenuFolder", NAME, "TARGETDIR", f"[TARGETDIR]{NAME}.exe",
                      None, None, None, None, None, None, "TARGETDIR")],
    },
}
setup(name=NAME, version=VERSION, author="BJC DOVIER SL", description="Presupuestos y clientes",
      options={"build_exe": build_options, "bdist_msi": installer},
      executables=[Executable(str(SRC / "calculadora_costes" / "__main__.py"), target_name=NAME,
                              base="gui", icon=str(icon), shortcut_name=NAME, shortcut_dir="DesktopFolder")])

def preparar_asistente(path):
    """Traduce los diálogos de cx_Freeze y ajusta la apertura de la aplicación."""
    import msilib

    db = msilib.OpenDatabase(str(path), msilib.MSIDBOPEN_TRANSACT)

    def update(query, *values):
        params = msilib.CreateRecord(len(values))
        for n, value in enumerate(values, 1):
            params.SetString(n, value)
        view = db.OpenView(query)
        view.Execute(params)
        view.Close()

    actions = {"Cancel":"Cancelar", "Finish":"Finalizar", "< Back":"< Atrás", "Back":"Atrás", "Next":"Siguiente",
               "Next >":"Siguiente >", "New":"Nueva", "Up":"Subir", "Yes":"Sí", "Abort":"Detener",
               "Ignore":"Omitir", "Ok":"Aceptar", "Retry":"Reintentar", "Exit":"Salir", "Return":"Volver",
               "Pondering...":"Preparando…", "Status:":"Estado", "Progress done":"Completado"}
    title = r"{\VerdanaBold10}"
    controls = {
        ("ExitDialog", "Description"): "Pulsa Finalizar para cerrar el instalador.",
        ("ExitDialog", "Title"): title + "[ProductName] ya está instalado",
        ("ExitDialog", "LaunchOnFinish"): "Abrir [ProductName] al terminar",
        ("FatalError", "Title"): title + "No se pudo instalar [ProductName]",
        ("FatalError", "Description1"): "Hubo un error durante la instalación. Cierra el asistente y vuelve a intentarlo.",
        ("UserExit", "Title"): title + "Se interrumpió la instalación",
        ("UserExit", "Description1"): "Puedes volver a abrir el instalador cuando quieras continuar.",
        ("PrepareDlg", "Description"): "Espera mientras se prepara la instalación en este equipo.",
        ("PrepareDlg", "Title"): title + "Instalar [ProductName]",
        ("SelectDirectoryDlg", "Title"): title + "Carpeta de instalación",
        ("MaintenanceTypeDlg", "Title"): title + "Modificar [ProductName]",
        ("MaintenanceTypeDlg", "BodyText"): "Elige si quieres reparar o quitar la aplicación.",
        ("ProgressDlg", "Text"): "Espera mientras se aplican los cambios en este equipo.",
        ("ProgressDlg", "Title"): r"{\DlgFontBold8}Configurando [ProductName]",
        ("CancelDlg", "Text"): "¿Quieres cancelar la instalación de [ProductName]?",
        ("FilesInUse", "Title"): r"{\DlgFontBold8}Archivos en uso",
        ("FilesInUse", "Description"): "Hay archivos abiertos que deben actualizarse.",
        ("FilesInUse", "Text"): "Cierra las aplicaciones indicadas y pulsa Reintentar para continuar.",
        ("WaitForCostingDlg", "Text"): "Comprobando el espacio disponible en el disco…",
    }
    view = db.OpenView("SELECT `Dialog_`, `Control`, `Text` FROM `Control`")
    view.Execute(None)
    while rec := view.Fetch():
        dialog, control, value = (rec.GetString(i) for i in (1, 2, 3))
        translated = controls.get((dialog, control), actions.get(value))
        if control == "Description2":
            translated = "Pulsa Finalizar para salir."
        if translated:
            update("UPDATE `Control` SET `Text`=? WHERE `Dialog_`=? AND `Control`=?", translated, dialog, control)
    view.Close()
    update("UPDATE `Dialog` SET `Title`=?", "Instalación de [ProductName]")
    update("UPDATE `RadioButton` SET `Text`=? WHERE `Value`=?", "&Reparar [ProductName]", "Repair")
    update("UPDATE `RadioButton` SET `Text`=? WHERE `Value`=?", "&Quitar [ProductName]", "Remove")
    update("UPDATE `Property` SET `Value`=? WHERE `Property`=?", "3082", "ProductLanguage")
    update("UPDATE `CustomAction` SET `Target`=? WHERE `Action`=?", f'"[TARGETDIR]{NAME}.exe"', "VSDCA_Launch")
    summary = db.GetSummaryInformation(1)
    architecture = summary.GetProperty(7).decode("ascii").split(";")[0]
    summary.SetProperty(7, architecture + ";3082")
    summary.Persist()
    db.Commit()


if "bdist_msi" in sys.argv:
    preparar_asistente(OUT / installer["output_name"])
