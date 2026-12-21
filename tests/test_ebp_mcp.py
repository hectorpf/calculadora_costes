"""El puente opcional solo comparte recuentos y abre la revisión en el escritorio."""
import asyncio
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs" / "ejemplo-ebp"


@unittest.skipUnless(importlib.util.find_spec("mcp"), "El puente de EBP es opcional")
class EbpBridgeTests(unittest.TestCase):
    def test_stdio_shares_counts_only_and_checks_the_application(self):
        from mcp import ClientSession
        from mcp.client.stdio import stdio_client, StdioServerParameters

        async def run():
            spec = StdioServerParameters(
                command=sys.executable, args=[str(ROOT / "scripts" / "mcp_ebp.py")],
                env={"BJC_EBP_CARPETA": str(SAMPLE), "BJC_GESTION_EXE": "sin-instalar",
                     "PYTHONUTF8": "1"})
            async with stdio_client(spec) as streams, ClientSession(*streams) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                self.assertEqual(tools, {"comprobar_exportacion_ebp", "abrir_revision_ebp"})
                result = await session.call_tool("comprobar_exportacion_ebp", {})
                self.assertFalse(result.is_error)
                self.assertEqual(json.loads(result.content[0].text), {
                    "estado": "leído", "filas": 2, "para_revisar": 0, "inactivos": 1,
                    "direcciones": 2, "contactos": 2})
                self.assertNotIn("example.invalid", str(result))
                self.assertNotIn("DEMO", str(result))
                opened = await session.call_tool("abrir_revision_ebp", {})
                self.assertIn("BJC_GESTION_EXE", opened.content[0].text)

        asyncio.run(asyncio.wait_for(run(), timeout=45))

    def test_handoff_only_opens_the_configured_folder_for_review(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import mcp_ebp

        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "BJC Gestion.exe"
            program.touch()
            env = {"BJC_EBP_CARPETA": str(SAMPLE), "BJC_GESTION_EXE": str(program)}
            with patch.dict(os.environ, env), patch.object(mcp_ebp.subprocess, "Popen") as start:
                mcp_ebp.abrir_revision_ebp()
                start.assert_called_once()
                self.assertEqual(start.call_args.args[0], [str(program), "--revisar-clientes", str(SAMPLE)])
                self.assertEqual(start.call_args.kwargs["cwd"], program.parent)
