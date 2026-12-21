# Comprobaciones del proyecto

## Simplificación de uso — 0.6.0, 08/10/2026

Entorno Windows, Python 3.14.2 y PySide6 6.11.2. Aplicación Qt arrancada y ejercitada con datos sintéticos aislados.

- **46 pruebas automatizadas, OK**: las 37 existentes y 9 regresiones de interfaz. Las nuevas cubren cobro parcial/completo y doble activación, retirada con confirmación, consulta de facturas sin edición, orden y limpieza de filtros, saldo histórico con cobros posteriores, cobro previo a emisión, gastos anuales y pagos al corte, formulario de gasto y edición de conceptos sin pérdida de datos.
- **5 comprobaciones Qt de presupuestos y 10 de gestión, OK**. El escenario de facturas mensuales ya no cruza por accidente al mes anterior durante los primeros siete días del mes.
- **Capturas nativas a escalas efectivas del 125 %, 150 % y 200 %**. Obtenidas con `QT_SCALE_FACTOR` sobre la sesión Windows al 150 %; no se cambió la configuración global del equipo. Se comprobó el tamaño de ventanas y diálogos respecto al área disponible, y se revisaron visualmente las pantallas principales y los controles de guardado. A 200 % hay desplazamiento vertical para acceder al contenido completo.
- **Datos del usuario conservados**: las huellas SHA-256 de los 14 archivos de `output/`, incluida SQLite, son iguales a las del inicio de la implementación.

Evidencia: `work/simplificacion-2026-10-07/pruebas-finales.txt`, `recorrido-presupuestos.txt`, `recorrido-gestion.txt`, `integridad-datos.json` y subcarpetas `125/`, `150/`, `200/`. La copia previa del código está en `antes.zip`. [Guía y capturas de la entrega](simplificacion.md).

Esto comprueba los recorridos y la geometría examinados. La prueba con la administrativa, un historial de gran volumen y la revisión exhaustiva con lector de pantalla siguen pendientes.

## Gestión del negocio — 0.5.0, 30/09/2026

Entorno Windows, Python 3.14.2, PySide6 6.11.2 y PyMuPDF 1.28.2. Capturas nativas a escala 150 %.

- **37 pruebas automatizadas, OK**: 19 existentes y 18 de gestión. Clientes, versiones, copia, borradores, cobros parciales/correcciones, importación antigua, anticipos con/sin fecha, cobro anterior a emisión, saldo histórico, YTD, antigüedad/120 días, gastos/IVA, recurrencias, fallo de publicación y versión de base desconocida.
- **5 comprobaciones Qt existentes, OK**: presupuesto, recuperación, margen, agrupación y catálogo. Ejecutadas de nuevo sobre esta versión.
- **10 comprobaciones Qt de gestión, OK**: 300 %, ficha/selección, plazos/autofill, edición sobre hoja/borrador/PDF, parcial/pagada/corrección, versiones/cobros, gastos pagados, filtros, mes/YTD/detalles y recuperación de errores sin duplicar datos.
- **Revisión visual**: presupuesto, facturas, mes/YTD, cartera, gastos, clientes, editor, ficha, cobros, gastos, versiones, borradores y PDF rehecho. Hoja completa al abrir, generación fija, formularios desplazables y fechas completas.
- Pruebas en directorios temporales; muestras de revisión en work/management-review/. Los archivos de uso del usuario se conservan. Auditoría completa y capturas en [gestion.md](gestion.md).
- Compatibilidad adicional: copia temporal del documento ya presente en output, PDF/JSON válido y originales sin modificar (huellas anteriores/posteriores iguales).

No se afirma un piloto con la empresa ni una prueba de instalador. Son fases pendientes del plan.

## Rediseño Qt — 2026-09-30

Entorno observado: Windows con escalado 150 %, Python 3.14.2, PySide6 6.11.2 y openpyxl 3.1.5.

Se arrancó la aplicación con una carpeta temporal y se capturaron sus tres páginas. La ventana de 1115 × 628 píxeles lógicos produce una imagen de 1673 × 942 físicos. Las comparaciones normalizan ese píxel de redondeo a los 1672 × 941 de las referencias.

- [Presupuesto](preview_presupuesto.png): EN001 × 4.000, 10 % sobre coste, como la referencia.
- [Catálogo](preview_catalogo.png): 20 servicios, filtros, importes, actividad y acciones.
- [Historial](preview_historial.png): estado vacío, ilustración, cabecera de tabla y acciones.

La revisión incluye vistas completas y detalles conjuntos de fuente e implementación. Resultado y diferencias menores en [design-qa.md](../design-qa.md).

**Importes observados en la captura:** coste 7.495,00 €, beneficio 749,50 € y precio 8.244,50 €. El ejemplo inicial conserva 25 % sobre coste; la revisión visual cambia el campo a 10 % para igualar la imagen.

No se han vuelto a ejecutar las pruebas automatizadas en esta iteración de diseño. El recorrido de interfaz existente se ha adaptado a Qt para una ejecución posterior cuando se solicite verificación.

## Resultados históricos de la primera entrega — 2026-09-29/30

La entrega anterior utilizaba Tkinter 8.6, Python 3.14.2, openpyxl 3.1.5 y Pillow 12.3.0.

- **19 pruebas automatizadas, OK:** cálculos, límites, precisión, XLSX, guardado atómico, tarifas copiadas, archivos dañados y HTML.
- **5 comprobaciones GUI, OK:** ejemplo al 25 %, guardar/reabrir, margen inválido/equivalente, agrupación de unidades y catálogo/búsqueda.
- Botones revisados a 1120 × 620 en la presentación anterior.
- Arranque con una preferencia de Excel ausente: aviso y recuperación del catálogo sintético.

Esos resultados describen aquella versión. En 0.5.0 se vuelven a ejecutar el motor, almacenamiento y recorrido ya adaptado a Qt; resultado vigente arriba.

## Cómo repetir las comprobaciones

Desde la raíz del proyecto, en PowerShell:

```powershell
$env:PYTHONPATH = "src"
$env:PYTHONIOENCODING = "utf-8"
py -3 -m unittest discover -s tests -v
py -3 scripts/check_gui.py
py -3 scripts/check_management_gui.py
```

Si usas .venv, sustituye py -3 por .\.venv\Scripts\python.exe.

El script GUI necesita una sesión gráfica y usa una carpeta temporal: no modifica output/ ni los presupuestos del usuario. Conserva los cinco casos existentes, revisa los botones a 1120 × 628 y genera sus capturas y resultado en work/, sin sustituir las imágenes aprobadas del rediseño en docs/.

## Alcance y aceptación

Las capturas sirven para revisar la aplicación nativa. No se ha realizado un piloto con una persona de la empresa ni una comparación con pedidos reales. La factura se ha revisado mediante el editor y PDFs de una y tres páginas, y se ha comprobado el versionado/cobro en 0.5.0. El instalador sigue pendiente.
