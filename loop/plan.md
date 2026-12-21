# Plan de trabajo

**Actualizado:** 2026-09-30.

El plan agrupa catálogo, motor e interfaz en una primera entrega sintética. El 2026-09-30 se incorporaron el rediseño a partir de tres capturas y la segunda fase: factura desde el modelo PDF recibido, con editor previo y guardado de la versión confirmada.

## Preparación previa a fase 0 — Estructura inicial

- [x] Crear el repositorio de trabajo en C:\Users\HPF\Desktop\repos\calculadora_costes.
- [x] Crear la carpeta loop con objetivo, instrucciones, plan, estado, decisiones, fallos e iteraciones.
- [x] Crear la base Python/Tkinter y run.bat.
- [x] Crear un primer catálogo y motor provisional.
- [x] Dejar una comprobación ejecutable del motor.
- [x] Revisar el prototipo y sustituir los elementos que ya no cumplen la petición actual.

**Salida:** base de código y seguimiento disponibles. El CSV y el borrador de factura de esa preparación quedan sustituidos por Excel y un resumen interno.

## Fase 0 — Alcance de la simulación

- [x] Confirmar aplicación local para Windows y mantenimiento de tarifas por una persona no técnica.
- [x] Autorizar productos y precios ficticios para desarrollar.
- [x] Recibir el logo y extraer la identidad corporativa.
- [x] Definir el esquema Excel y las fórmulas provisionales en decision.md.
- [x] Separar preparación fija y coste unitario; definir redondeo de la simulación.
- [x] Reservar la factura para la segunda fase, según la instrucción del usuario.

**Salida:** alcance suficiente para implementar y revisar la primera fase. La validación de reglas y datos reales de la empresa queda en la fase 4.

## Fase 1 — Aplicación sobre datos sintéticos

### 1.1 Catálogo Excel

- [x] Crear productos_sinteticos.xlsx con 20 servicios, categorías, unidades, precios ficticios y notas.
- [x] Añadir celdas de precio destacadas, validación Sí/No y guía con ejemplo de 4.000 libros.
- [x] Leer XLSX y validar esquema, códigos, precios, productos activos y límites.
- [x] Abrir el Excel desde la aplicación, actualizar tarifas y elegir otro catálogo compatible.
- [x] Conservar el catálogo anterior si la actualización falla.

### 1.2 Identidad e interfaz

- [x] Conservar el logo original y preparar una versión transparente optimizada dentro del repositorio.
- [x] Aplicar azul corporativo, tipografía legible y jerarquía de información.
- [x] Crear pantallas de presupuesto, productos/tarifas e historial.
- [x] Permitir añadir servicios, agrupar cantidades, editarlas y quitar líneas.
- [x] Revisar la ventana con el escalado de Windows y comprobar los botones a 1120 × 620.

### 1.3 Cálculo y persistencia

- [x] Calcular fijo por servicio + coste unitario × cantidad y mostrar el desglose.
- [x] Ofrecer recargo sobre coste y margen sobre venta, mostrando euros y ambos porcentajes.
- [x] Rechazar cantidades inválidas, costes negativos y márgenes iguales o mayores que 100 %.
- [x] Guardar presupuestos de forma atómica con identificador único y copia de las tarifas.
- [x] Recuperar trabajos; guardar una modificación como otro presupuesto.
- [x] Avisar antes de descartar cambios sin guardar.
- [x] Conservar archivos dañados y evitar que bloqueen el historial.

### 1.4 Documentos y comprobaciones

- [x] Crear resumen HTML interno imprimible con logo y datos del presupuesto guardado.
- [x] Dejar el botón de factura previsto y deshabilitado hasta recibir la plantilla.
- [x] Superar 19 pruebas automatizadas y 5 comprobaciones del flujo de interfaz.
- [x] Revisar visualmente Excel, pantalla de presupuesto y catálogo.
- [x] Actualizar documentación y todos los archivos del loop.
- [ ] Recibir la revisión del usuario sobre esta primera entrega.

**Salida técnica:** primera aplicación utilizable con datos sintéticos. La revisión del usuario sigue pendiente.

### 1.5 Rediseño según las referencias del usuario — 2026-09-30

- [x] Conservar las tres imágenes de referencia en el proyecto.
- [x] Adaptar la presentación a Qt/PySide6 y reutilizar cálculo, Excel, persistencia y documentos.
- [x] Reproducir barra lateral, cabecera, jerarquía, tarjetas, controles, tablas, botones y estado vacío.
- [x] Incorporar recursos visuales y atribución de iconos.
- [x] Revisar las tres pantallas y detalles al mismo tamaño que las referencias.
- [x] Corregir problemas de recorte y captura; documentar la revisión en design-qa.md.
- [x] Adaptar la comprobación ejecutable existente a los controles Qt y actualizar instrucciones.
- [ ] Recibir la revisión del usuario sobre el rediseño.

**Salida:** rediseño implementado y revisado visualmente. Las pruebas automatizadas de la entrega anterior no se han repetido en esta iteración.

## Fase 2 — Factura con el modelo de la empresa

1. [x] Recibir e inspeccionar Factura A_FA260184.pdf: A4, logotipo, tablas oliva, fuentes y campos.
2. [x] Preparar una plantilla vectorial sin datos del cliente ni importes anteriores.
3. [x] Incorporar los datos del emisor y condiciones iniciales del modelo a config/empresa.json.
4. [x] Definir venta desde el presupuesto, conservando cantidades y total a céntimos; documentar preparación y redondeo editables.
5. [x] Confirmar con el usuario serie DEMO para la etapa sintética; proponer números locales y permitir editarlos.
6. [x] Abrir un editor sobre la hoja real antes de guardar el PDF: textos, cliente, fechas, condiciones, cantidades, precios, IVA y anticipos.
7. [x] Añadir/quitar/ordenar conceptos y notas; zoom, guías y acceso a campos mediante teclado.
8. [x] Calcular importes desde la edición y mantener idénticos PDF de vista previa y PDF confirmado.
9. [x] Guardar y recuperar borradores sin emitir PDF; avisar al cerrar con cambios.
10. [x] Habilitar Generar factura desde el presupuesto guardado y añadir historial de facturas.
11. [x] Publicar PDF y datos editados juntos; conservar vínculo con presupuesto, huellas y número sin sobrescritura.
12. [x] Crear copias editables con otro número conservando las facturas previas.
13. [x] Generar y revisar ejemplos de una y tres páginas, conceptos largos, cuatro IVA y anticipo; conservar muestra DEMO y evidencia.
14. [x] Actualizar instrucciones, dependencias y archivos del loop.
15. [ ] Recibir la revisión del usuario sobre el editor y el reparto de conceptos.

**Salida:** funcionalidad de factura integrada en versión 0.4.0. La serie DEMO está confirmada. El formato procede del modelo y la validación con datos reales permanece en fase 4. Evidencia y alcance en docs/facturacion.md; no se han ejecutado suites automatizadas nuevas.

## Fase 3 — Distribución para Windows

La mejora de gestión descrita abajo precede al empaquetado.

1. [ ] Confirmar versión y arquitectura de Windows, permisos y usuarios del equipo.
2. [ ] Empaquetar la aplicación para ejecutarla sin instalar Python.
3. [ ] Incluir logo, plantilla y catálogo inicial en el paquete.
   - Revisar las condiciones de distribución de Qt/PySide6 y PyMuPDF al preparar el paquete.
4. [ ] Guardar datos y tarifas editables en una carpeta del usuario, separada del programa instalado.
5. [ ] Crear instalador y acceso directo; definir actualización conservando datos.
6. [ ] Verificar instalación, primer arranque y desinstalación en un equipo limpio.
7. [ ] Entregar instrucciones breves de instalación, uso, actualización y copia de seguridad.

**Salida:** instalador o paquete autónomo revisado en el Windows objetivo.

## Fase 4 — Validación con la empresa y entrega

1. [ ] Recibir datos reales autorizados y ejemplos de pedidos con resultados conocidos.
2. [ ] Confirmar procesos incluidos, unidades y si los fijos se cobran por servicio, pedido o tirada.
3. [ ] Confirmar beneficio, redondeo, descuentos e impuestos necesarios; implementar solo reglas acordadas.
4. [ ] Importar tarifas reales en un catálogo local que no se publique en Git.
5. [ ] Realizar un recorrido con una persona no técnica: cambiar tarifa, presupuestar, guardar, recuperar y facturar.
6. [ ] Corregir fricciones y comparar resultados con los casos de referencia de la empresa.
7. [ ] Comprobar copia/restauración y conservación de datos tras actualizar.
8. [ ] Obtener aceptación de la empresa y documentar la versión entregada.

## Criterios de aceptación

| Etapa | Criterio | Estado |
| --- | --- | --- |
| Primera fase | Excel editable con datos sintéticos e instrucciones | Cumplido |
| Primera fase | 4.000 libros EN001: coste 7.495,00 €, beneficio 1.873,75 €, precio 9.368,75 € | Comprobado |
| Primera fase | Guardado e historial conservan las tarifas originales | Comprobado |
| Primera fase | Logo, colores corporativos y botones visibles | Revisado |
| Rediseño | Tres pantallas comparadas con las referencias aportadas | Revisado en design-qa.md |
| Primera fase | Revisión del usuario | Pendiente |
| Segunda fase | Editor sobre plantilla y PDF de la versión confirmada | Implementado; ejemplos revisados |
| Segunda fase | Serie DEMO, borradores, historial y conservación de documentos | Implementado |
| Segunda fase | Revisión del usuario y reglas definitivas de la empresa | Pendiente |
| Distribución | Instalación sin Python y conservación de datos | Pendiente |
| Entrega | Uso por persona no técnica y resultados reales aceptados | Pendiente |

## Iteración de gestión 360 — petición de 30/09/2026

### Requisitos y plan de ejecución

1. [x] Beneficio libre: entrada de 300 % y superiores sobre coste; retirar el límite visual del deslizador. Conservar la definición matemática de margen sobre venta.
2. [x] Resaltar preparación y gastos en rojo suave, beneficios y cobros en verde; conservar la línea azul corporativa y accesibilidad.
3. [x] Registrar empresas clientes reutilizables, datos fiscales, dirección, contacto y condiciones a 60/90/120 días o plazo personalizado. El usuario confirma que se refiere a clientes a los que BJC factura.
4. [x] Seleccionar empresas desde un desplegable para rellenar automáticamente presupuesto y factura; guardar/actualizar la ficha desde el editor.
5. [x] Crear navegación principal Presupuestos / Facturas / Resumen mensual, con catálogo, presupuestos guardados y empresas como herramientas de gestión.
6. [x] Centralizar todas las facturas, con búsqueda y filtros de empresa, mes de emisión y estado; mostrar totales de la selección.
7. [x] Editar y rehacer facturas como versiones de un mismo documento, conservando PDFs anteriores y contabilizando una sola versión vigente. Mantener además copias con número nuevo.
8. [x] Registrar cobros, parciales y completos, con fechas reales; marcar pagada, corregir movimientos y recuperar historial. Conservar cobros y empresa al rehacer una factura; impedir reducciones por debajo de lo cobrado.
9. [x] Registrar gastos de empresa por mes: empleados, luz, agua, limpieza, alquiler y Otros; proveedor, IVA, vencimiento, pago y recurrencia mensual editable.
10. [x] Resumen mensual y acumulado del año: facturación, cobros, deuda, vencido, gastos y resultado orientativo, con bases comparables e IVA explícito.
11. [x] Añadir evolución mensual, cartera por antigüedad y previsión de vencimientos a 120 días; permitir abrir el detalle que explica los totales.
12. [x] Incorporar gastos fijos al dashboard y documentar las reglas del resultado. Costes de producción desde presupuestos vinculados, indicando cobertura incompleta.
13. [x] Conservar compatibilidad con presupuestos/facturas anteriores; persistencia transaccional local sin nuevas dependencias.
14. [x] Comprobar cálculos, filtros, edición/versionado, cobros, plazos, gastos recurrentes y recorridos Qt con datos temporales; revisar todas las nuevas pantallas y el PDF rehecho.
15. [x] Actualizar README, definiciones de métricas y todo el loop; auditar cada requisito contra evidencia vigente antes de cerrar el objetivo.

**Criterio de salida:** todos los recorridos anteriores implementados, ejecutables y comprobados en la aplicación existente. El instalador sigue en la fase de distribución. No se cargarán muestras financieras en los datos del usuario.

**Salida alcanzada:** versión 0.5.0. 37 pruebas y 15 recorridos Qt superados; capturas y PDF rehecho revisados. Auditoría completa en docs/gestion.md. Las fases 3 y 4 permanecen pendientes.

## Iteración visual — Controles numéricos y de fecha, 30/09/2026

1. [x] Localizar los botones nativos de año, plazos y fechas en todas las pantallas y diálogos.
2. [x] Usar el estilo común Qt para botones − / + horizontales y desplegables de fecha planos, con los colores del control de cantidad existente.
3. [x] Revisar capturas del resumen, ficha de empresa, editor, gastos y cobros; mantener cifras y fechas completas, rangos y funcionamiento.
4. [x] Actualizar el loop y la procedencia de los iconos. No añadir ni ejecutar suites automatizadas para este ajuste de presentación.

**Salida:** aspecto unificado en la aplicación existente; capturas en work/controls-review/. Solo se modifica el estilo y sus recursos gráficos.
