# BJC Gestión 0.7.0 · Auditoría y validación

**Fecha de la prueba** · 19 de diciembre de 2026  
**Resultado** · Apta para un piloto local con datos de prueba. La migración real y la emisión de facturas quedan pendientes de validación.

[Recorrido interactivo con 29 capturas](Recorrido-BJC.html) · [Guía imprimible](Guia-rapida-BJC.pdf) · [Preparación de EBP](ebp.md)

## Qué ha cambiado

| Paso | Problema observado | Intervención y resultado |
| --- | --- | --- |
| 1. Inicio | El trabajo habitual empezaba en un resumen y obligaba a buscar el presupuesto. | Se abre la hoja de presupuesto en blanco. La navegación permanece visible y se usan los controles de ventana de Windows. Comprobado en las cuatro escalas. |
| 2. Clientes | El acceso a las fichas estaba apartado. Los nombres parecidos y la transcripción del NIF podían provocar errores. | La búsqueda admite texto sin tildes y encuentra contactos adicionales. Un NIF o código exacto puede completar el nombre. Si hay varias coincidencias hay que identificar la ficha. Las inactivas no se ofrecen para nuevos trabajos. |
| 3. EBP | Faltaba una importación verificable de clientes y personas o sedes vinculadas. | Se revisan columnas, estados y coincidencias antes de escribir. Las actualizaciones requieren una selección explícita. Los campos adicionales se conservan. Se probaron CSV, TXT, Excel, JSON y el puente MCP con datos de ensayo. Falta una exportación de la edición real. |
| 4. Cálculo | La cantidad inicial de 4.000 podía colarse en un presupuesto. Faltaba protección al corregir o guardar. | La cantidad empieza vacía. Intro añade, Deshacer revierte el último cambio y una cantidad pendiente bloquea el guardado. Se verifica el margen y se identifica la fila de costes fuera de rango. |
| 5. Oferta | El resumen interno exponía el coste y el beneficio. Un encargo antiguo podía reutilizar precios desactualizados. | El PDF de cliente muestra servicios, cantidades y total sin IVA. Se comprobó el texto y la paginación. Se puede localizar y copiar el trabajo, comparar tarifas y mantener el original. |
| 6. Facturación y cobros | Una versión podía desaparecer de la cartera al perder el primer JSON. Los fallos de guardado y las ediciones simultáneas podían dejar revisiones falsas o perder un borrador. | Se usa el registro de la versión vigente. Se simularon falta del original, errores de publicación y de SQL y dos editores con cambios distintos. Se protege la versión reciente al guardar, emitir o descartar. La serie sigue siendo DEMO. |
| 7. Gastos y resumen | Había que recorrer el resumen para registrar un gasto. Las cifras de cobro y de facturación tienen alcances diferentes. | Hay un acceso directo a Gastos y pagos y etiquetas de periodo e IVA. Se probaron saldos a fecha de corte, pagos parciales, gastos recurrentes y detalle. El resultado es una estimación. |
| 8. Tarifas y copias | El Excel podía confundirse con la plantilla instalada. Trasladar solo los PDF dejaba datos atrás. | Se trabaja sobre una copia del Excel. Hay copias manuales y otra previa a cada importación. Se ha ensayado la recuperación en un perfil vacío, incluidos documentos, contactos y cobros. Falta el piloto en el equipo de destino. |

## Evidencia de ejecución

- **86 pruebas automatizadas superadas**, incluidas dos con el paquete MCP opcional. Se ejecutaron además **5 pruebas del recorrido de presupuesto** y **10 de gestión** con Qt. Los casos con errores provocados comprobaron tanto el aviso como la ausencia de cambios no confirmados.
- **80 capturas de control de la aplicación actual**, 20 estados por escala. Se usaron ventanas reales de Qt renderizadas fuera de pantalla con datos de ensayo. Se comprobó el tamaño de los botones y el desplazamiento del área principal. Las tablas y las fichas largas pueden necesitar desplazamiento interior. El lienzo selecciona capturas de antes y después y una representación del PDF.
- **Presupuesto de referencia** con 1.200 libros y 1.200 cubiertas. El coste es 2.691,00 €, el beneficio 672,75 € y la venta sin IVA 3.363,75 €. Con una tarifa de prueba de 2 € por libro, la comparación propone 3.588,75 €. Conservar precios deja el importe anterior. Aplicar el cambio y deshacer devuelve el cálculo inicial.
- **50.000 fichas ficticias** en un lote JSON local. En una pasada, la lectura tardó 1,01 s, la revisión 2,19 s y el guardado con copia 3,58 s. La segunda revisión dio 50.000 filas sin cambios en 3,42 s. La apertura de la ventana tardó 2,08 s, cargar la agenda 1,54 s y filtrar por el último nombre unos 26 ms. Son medidas orientativas en este equipo con una composición determinada de campos.
- **Traslado desde la edición anterior** sobre una copia temporal de la carpeta de trabajo. Se conservaron 1 ficha, 5 presupuestos, 4 facturas, 3 cobros y el contenido de los 17 documentos JSON, HTML y PDF. La comparación de los 23 archivos originales de `output/`, `data/` y `config/` no mostró cambios. Esos datos no forman parte del paquete de entrega.
- **MCP** comprobado por el protocolo `stdio`. Se descomprimió el paquete técnico en una carpeta temporal con espacios y se ejecutaron sus dos pruebas en un entorno limpio. El servidor reconoció los tres CSV distribuidos en el paquete Windows y devolvió recuentos de 2 clientes, 1 inactivo, 2 direcciones y 2 contactos. No se conectó un ERP real.
- **Guía rápida y lienzo**. Se renderizaron las dos páginas del PDF y se comprobaron sus enlaces internos y límites. En el navegador se recorrieron los ocho pasos y las 29 capturas, el zoom, Escape, las flechas, Inicio, Fin, las seis casillas y el reinicio. El HTML lleva incorporadas las imágenes y no necesita recursos de red. El navegador de control no permitía abrir rutas de disco, por lo que se ejercitó una copia idéntica por HTTP en un servidor temporal exclusivo de la máquina. Al terminar se cerró el servidor.

| Escala efectiva | Área de trabajo en píxeles lógicos | Ventana ensayada |
| ---: | ---: | ---: |
| 100 % | 1920 × 1008 | 1115 × 628 |
| 125 % | 1536 × 806 | 1320 × 752 |
| 150 % | 1280 × 672 | 1244 × 618 |
| 200 % | 960 × 504 | 924 × 450 |

## Instalador y traslado a otro ordenador

El [paquete de Windows](../dist/BJC-Gestion-0.7.0-Windows.zip) reúne el MSI, la guía, el recorrido, las instrucciones y tres listados ficticios. El [puente MCP opcional](../dist/BJC-EBP-MCP-0.7.0.zip) está separado para el técnico. Se verificaron el contenido y la integridad de ambos ZIP.

El [MSI para Windows x64](../dist/Instalar-BJC-Gestion-0.7.0.msi) mide 72.970.240 bytes. Tras la extracción administrativa, los **766 archivos** coincidieron por SHA-256 con la compilación. Se comprobaron los recursos incluidos, la configuración por usuario, el idioma español y los accesos del escritorio e Inicio. Se inició el ejecutable extraído con un perfil temporal y la opción de revisión de EBP. La base superó su comprobación interna y permaneció sin fichas ni documentos antes de confirmar.

Huella SHA-256 del MSI de esta entrega

```text
1f3131205f730b574280d7c98d381d4c41212bc44e6b60144fa088c0ea9510f0
```

El instalador está sin firmar. No se instaló ni se desinstaló software en el perfil habitual de Windows. El escritorio estaba bloqueado durante la prueba de control remoto. El arranque, la extracción, el renderizado y los ensayos Qt no sustituyen una instalación completa ni la interacción de una persona con su ratón, teclado y monitor.

## Prueba de aceptación pendiente

Abre **Prueba de uso** en el recorrido. Pide a la persona que encuentre un cliente por código, prepare el trabajo y corrija una línea, elija el PDF adecuado, repita el encargo sin alterar el original, anote un cobro parcial de prueba y localice una copia. Observa en qué momento necesita indicaciones. Las casillas se reinician al cerrar el archivo y no registran datos personales.

Antes de la transición, contrasta una muestra autorizada de la edición instalada de EBP y sus campos, revisa tarifas, emisor y serie, prueba la recuperación en el destino y verifica la instalación y la desinstalación en un equipo de ensayo. No se han certificado la accesibilidad con lector de pantalla, la tolerancia ante un corte físico de corriente ni la idoneidad de la facturación para uso real.

## Repetir las pruebas desde el proyecto

Los tests usan carpetas temporales. En el equipo de validación se usaron Python 3.14.2, PySide6 6.11.2, PyMuPDF 1.28.2, openpyxl 3.1.5, defusedxml 0.7.1 y MCP 2.3.0. Si falta MCP se omiten las dos comprobaciones del protocolo.

```powershell
$env:PYTHONPATH = "src;scripts;tests"
$env:PYTHONUTF8 = "1"
$env:QT_QPA_PLATFORM = "offscreen"
$env:CALCULADORA_COSTES_DATA_DIR = Join-Path (Get-Location) "work\pruebas-aisladas"
python -m unittest discover -s tests -p "test*.py" -v
python scripts/check_gui.py
python scripts/check_management_gui.py
```

Para construir el MSI se usa un entorno de empaquetado independiente, sin el conector opcional. El script copia únicamente los recursos previstos, genera el icono a partir del logo y configura el asistente de Windows. [Configuración del ejecutable en cx_Freeze](https://cx-freeze.readthedocs.io/en/stable/setup_script.html) · [Opciones del instalador MSI](https://cx-freeze.readthedocs.io/en/latest/bdist_msi.html)

```powershell
py -3.14 -m venv .venv-build
$python = ".\.venv-build\Scripts\python.exe"
& $python -m pip install "cx-Freeze==8.8.0" "Pillow==12.3.0" "PySide6-Essentials==6.11.2" "PyMuPDF==1.28.2" "openpyxl==3.1.5" "defusedxml==0.7.1"
& $python scripts/crear_instalador.py bdist_msi
```

Las huellas pertenecen al paquete verificado. Un MSI recompilado tendrá su propia huella. Los escenarios visuales y registros de esta ejecución quedan en `work/auditoria-gestion/`, fuera de los datos de trabajo.
