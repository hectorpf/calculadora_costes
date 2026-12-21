# Registro de iteraciones

## 2026-09-26 — Prototipo y estructura inicial

- **Hecho:** se creó la estructura Python/Tkinter, catálogo CSV local, cálculo provisional, plantilla de factura HTML, instrucciones de arranque, prueba unitaria y archivos del loop.
- **Reglas temporales:** coste fijo + coste unitario por cantidad; porcentaje como recargo; factura solo como borrador HTML.
- **Comprobación:** listado de archivos revisado. La app y la prueba aún no se han ejecutado.
- **Siguiente:** arrancar en Windows, ejecutar la prueba, corregir incidencias y revisar el flujo con el usuario antes de fase 0.

## 2026-09-28 — Revisión previa a fase 0

- **Hecho:** el catálogo reconoce CSV con coma o punto y coma y codificación UTF-8 o Windows occidental; el formulario invalida el cálculo si cambian los campos que afectan al resultado.
- **Comprobación:** revisión estática de archivos y rutas; no se ejecutó la aplicación ni la prueba automatizada.
- **Siguiente:** ejecutar la primera revisión en Windows y corregir cualquier incidencia antes de iniciar fase 0.

## 2026-09-29 — Primera fase sobre datos sintéticos

- **Petición:** Excel inventado, logo optimizado, aplicación corporativa y factura reservada para la segunda fase.
- **Hecho:** catálogo XLSX de 20 servicios y guía, logo transparente, interfaz de presupuesto/catálogo/historial, cálculo de varias líneas y dos modos de beneficio.
- **Datos:** guardado JSON atómico, identificadores únicos, tarifas copiadas y recuperación de trabajos. Archivos inválidos conservados.
- **Documentos:** resumen HTML interno con logo; integración de factura prevista y deshabilitada.
- **Correcciones:** Excel sin max_row, controles fuera de ventana, captura con escalado de Windows y validación de metadatos dañados. Detalle en failure.md.
- **Comprobación:** 19 pruebas automatizadas OK y 5 comprobaciones del recorrido GUI OK. Excel y pantallas revisados visualmente.
- **Ejemplo:** 4.000 libros EN001 = 7.495,00 € de coste + 1.873,75 € de beneficio = 9.368,75 € sin IVA.
- **Plan:** primera fase agrupada; segunda fase factura; después paquete Windows y validación real.
- **Siguiente:** revisión del usuario y recepción del modelo de factura.

## 2026-09-30 — Cierre de la primera entrega

- **Comprobación adicional:** si se mueve el Excel elegido, la aplicación avisa y permite continuar con el catálogo sintético; se conservan las preferencias y los presupuestos.
- **Entrega:** código, Excel, recursos corporativos, capturas, instrucciones y loop actualizados en el repositorio solicitado.
- **Pendiente:** revisión del usuario, modelo de factura para fase 2 y posteriores tareas de distribución Windows y validación real.

## 2026-09-30 — Rediseño con tres capturas de referencia

- **Petición:** reproducir las pantallas aportadas cambiando el diseño.
- **Hecho:** presentación nativa Qt, estilos centralizados, cabecera, sidebar, tarjetas, controles de cantidad/beneficio, tablas y estado vacío del historial.
- **Recursos:** logo reutilizado; tres imágenes decorativas generadas y optimizadas; SVG de Tabler con licencia y procedencia.
- **Conservado:** código del cálculo, catálogo XLSX, modelo de datos, guardado JSON, resumen interno y reserva de factura para fase 2.
- **Revisión:** capturas de los widgets en ejecución a 1115 × 628 lógicos con escala 150 %, comparadas con las tres referencias completas y detalles. Ejemplo visual al 10 %: 7.495,00 + 749,50 = 8.244,50 €.
- **Correcciones:** recorte de campos/navegación, ancho de columnas, colocación del historial vacío y captura de ventana transparente.
- **Comprobaciones:** scripts/check_gui.py adaptado a Qt; no se ejecutan las pruebas automatizadas en esta iteración. Se conservan como evidencia histórica las 19 pruebas y 5 comprobaciones de la entrega anterior.
- **Documentación:** README, loop, procedencia de recursos y design-qa.md actualizados.
- **Siguiente:** revisión del usuario y recepción de la plantilla de factura.

## 2026-09-30 — Factura con editor previo, versión 0.4.0

- **Petición:** reproducir el PDF modelo, abrir un editor sobre la factura antes de generar PDF y guardar la versión editada dentro de la aplicación existente.
- **Confirmación:** el usuario elige la serie DEMO mientras se utilizan datos sintéticos.
- **Modelo:** factura A4 inspeccionada, estructura vectorial conservada y campos anteriores eliminados. Datos del emisor, IVA inicial, pago e IBAN extraídos del modelo; cliente anterior no reutilizado.
- **Implementación:** invoice.py gestiona validación, venta, IVA, ajuste, render y persistencia; invoice_ui.py ofrece hoja editable Qt, borradores e historial. Se reutilizan BudgetStore, cálculo, guardado atómico y controles visuales existentes.
- **Flujo:** presupuesto guardado → editor → cambios/revisión → PDF y JSON definitivos. Añadir, quitar y ordenar conceptos/notas; edición por clic y teclado; zoom y guías. La vista previa y el PDF guardado comparten bytes.
- **Persistencia:** publicación conjunta en carpeta nueva por número; huellas de edición y PDF, borradores recuperables, documentos dañados conservados y copia editable con otro número.
- **Artefactos:** factura DEMO desde el editor con concepto modificado, borrador recuperado y PDF final leído; base 8.244,50 €, IVA 1.731,35 €, total 9.975,85 €. Captura y muestra en docs/.
- **Revisión adicional:** 17 conceptos extensos, tres páginas, IVA 0/4/10/21 %, anticipo 100 € y total 17.163,62 €; todas las páginas renderizadas e inspeccionadas.
- **Comprobaciones:** generación/revisión de artefactos con Qt y PyMuPDF; no se añaden ni ejecutan suites automatizadas. El recorrido Qt existente se ajusta al botón de factura habilitado. Resultados históricos separados en la documentación.
- **Incidencias:** serialización de bytes de imagen en informe diagnóstico y número de ejemplo demasiado largo; soluciones registradas en failure.md.
- **Documentación:** requisitos, versión, README, procedencia de plantilla, docs/facturacion.md y todos los archivos del loop actualizados.
- **Siguiente:** revisión del usuario; distribución Windows y validación con datos reales en las fases siguientes.

## 2026-09-30 — Gestión del negocio, versión 0.5.0

- **Petición:** beneficio libre, gastos rojos, clientes reutilizables, facturas editables con seguimiento de cobro y tercera pestaña mensual/YTD con costes fijos.
- **Aclaración:** el usuario confirma que las empresas son clientes de BJC; no se añade un sistema de facturas de compra.
- **Plan:** quince tareas de ejecución y auditoría añadidas antes de distribución Windows. Todas completadas.
- **Presupuestos:** porcentaje libre 300 % probado, costes rojos y cliente desde ficha.
- **Gestión:** empresas, filtros de facturas, cobros/pagos parciales y completos, correcciones, fechas reales, anticipos y estados derivados.
- **Rehacer:** mismo número, PDF/JSON por versión, una vigente, originales y cobros conservados; borradores de revisión y copia con nuevo número.
- **Dashboard:** mes/YTD, ventas sin IVA, cobros/deuda con IVA, producción estimada con cobertura, gastos, resultado, tendencias, vencidos, 120 días y detalle por factura/cliente/cobro.
- **Gastos:** categorías solicitadas, IVA/vencimiento, pagos, ocurrencias mensuales, edición por mes o desde un mes y detención/archivo conservando pagos anteriores.
- **Persistencia:** SQLite estándar en céntimos/transacciones, compatible con JSON/PDF anteriores. No se añaden dependencias ni servicios.
- **Comprobaciones:** 37 pruebas automatizadas y 15 recorridos Qt (5 existentes + 10 de gestión), superados. Datos temporales o work/management-review; no se añaden muestras al historial del usuario.
- **Visual:** presupuesto 300 %, facturas, resumen, cartera, gastos, empresas, diálogos, versiones, borradores y PDF v2 revisados a escala Windows 150 %. Fechas completas, resultado negativo rojo y generación siempre visible.
- **Documentación:** README, docs/gestion.md, facturación/comprobaciones y todos los archivos loop. Auditoría explícita contra cada petición.
- **Siguiente:** revisión de uso, distribución Windows sin Python y aceptación de datos/reglas reales según plan. El objetivo de mejoras solicitado se entrega completo.

## 2026-09-30 — Ajuste visual de botones numéricos y de fecha

- **Petición:** sustituir las flechas nativas de los campos por controles acordes con el diseño, tomando como referencia el − / + de cantidad. Alcance exclusivamente visual.
- **Aplicado:** estilo compartido de QSpinBox y QDateEdit, cifra centrada, botones azul claro, bordes suaves y chevron azul. Variantes de tres SVG existentes, sin dependencias ni cambios de lógica.
- **Cobertura:** año del resumen, plazos en empresas y editor, fechas de gastos, anticipos y cobros/pagos.
- **Revisión visual:** cinco pantallas/diálogos y galería de controles, incluida la anchura original de 90 píxeles del año y los estados deshabilitados. Capturas en work/controls-review/ a escala 150 %.
- **Corrección durante la revisión:** quitar el padding adicional del campo numérico, porque Qt ya reserva el ancho de los dos botones; conservar el año completo sin ensancharlo.
- **Datos:** revisión sobre copias temporales de las muestras; los datos de uso permanecen intactos. No se añaden ni ejecutan pruebas automatizadas.
- **Entrega:** cambio cosmético aplicado sobre 0.5.0 y loop actualizado. Distribución y aceptación real siguen en las fases previstas.
