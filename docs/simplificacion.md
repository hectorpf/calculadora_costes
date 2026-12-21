# Simplificación de uso — 0.6.0

8 de octubre de 2026. Cambios aplicados en la aplicación Qt existente a partir de la auditoría de Facturas y Resumen mensual. Se mantiene el estilo azul, los cálculos, los archivos y las funciones de gestión.

## Qué cambia

| Hallazgo de la auditoría | Comportamiento implementado |
| --- | --- |
| Demasiadas acciones en Facturas | Registrar cobro como acción principal, Ver factura y Más opciones para corregir, consultar versiones, duplicar o abrir la carpeta. |
| Doble clic entraba a editar | Abre una ficha de consulta con total, cobrado, pendiente, fechas y movimientos. |
| Dos acciones para cobrar todo | Un único Guardar cobro con el saldo propuesto, importe y fecha editables. Admite cobros parciales. |
| Guardado rojo y formulario preparado para otro cobro | Confirmación verde con importe guardado y saldo restante. Guardar se desactiva; otro movimiento requiere Registrar otro cobro. |
| Retirada inmediata de movimientos | Confirmación con cliente, importe y fecha. Cancelar mantiene el movimiento. |
| Impagos difíciles de localizar | Por cobrar incluye cualquier mes, con vencidas primero y orden por vencimiento. Accesos Cobradas, Todas y Vencidas con contador. |
| Filtros poco evidentes | Búsqueda, Más filtros, resumen de filtros activos y Limpiar filtros. Meses expresados en palabras. |
| Cifras del periodo mezcladas con saldos | Tres tarjetas para facturación, cobros y gastos; bloques separados para pendiente al corte y resultado estimado. IVA y fechas visibles. |
| Resultado difícil de explicar | Fórmula con facturación, producción y gastos. Aviso junto al resultado si faltan costes. |
| Detalles y gráfico compiten con el resumen | Accesos desde cada cifra y Ver detalle y evolución. Se conservan los siete desgloses; el gráfico aclara que no representa beneficio. |
| Detalle histórico perdía el saldo anterior | Se conserva la fecha de corte. La ficha muestra cobros posteriores y estado actual. Volver al resumen mantiene el periodo elegido. |
| Gastos mensuales bajo una cabecera anual | La tabla usa los mismos gastos que la cifra del periodo. Los pagos posteriores al corte no alteran aquel pendiente. Previsiones mediante una casilla explícita. |
| Formulario de gastos denso | Datos habituales primero; proveedor, mes, vencimiento y repetición en Más detalles. La fecha de pago aparece al activar Ya está pagado. |
| Campos pequeños sobre el PDF | Nuevo Datos y conceptos con campos grandes y tabla editable. Aplicar y revisar actualiza la vista previa; la edición sobre la hoja sigue disponible. |
| Lectura y espacio insuficientes | Texto secundario mayor y más oscuro, filas de 34 px, más espacio para cliente y concepto. Ventanas adaptadas al área de pantalla y controles de guardado accesibles con desplazamiento cuando hace falta. |

La pantalla inicial es ahora **Resumen mensual**, reutilizando esa vista. Presupuestos continúa a un clic en el menú lateral.

## Recorridos cotidianos

### Registrar un cobro

1. Entra en **Facturas → Por cobrar** y busca el cliente o el número.
2. Selecciona la factura y pulsa **Registrar cobro**.
3. Si has cobrado todo, conserva el importe propuesto. Si has cobrado una parte, escribe esa cantidad.
4. Revisa la fecha y pulsa **Guardar cobro**.
5. Lee la confirmación del importe guardado y lo que queda. Pulsa **Terminar**.

Para corregir un movimiento, abre **Historial de cobros**, selecciónalo y pulsa **Corregir seleccionado**. **Retirar seleccionado** pide confirmación. En una factura cobrada, el acceso se llama **Ver / corregir cobros**.

![Lista diaria de facturas](simplificacion/facturas.png)

![Confirmación de un cobro parcial](simplificacion/cobro-guardado.png)

### Entender las estadísticas

Selecciona **Este mes**, **Otro mes** o **Acumulado del año**. El acumulado llega desde enero hasta el mes elegido. El intervalo exacto se muestra junto al selector.

**Facturado** utiliza las facturas emitidas en el periodo, sin IVA. **Cobros recibidos** utiliza la fecha real del cobro, con IVA: pueden corresponder a facturas anteriores. **Gastos de empresa** utiliza los gastos imputados al periodo, sin IVA.

**Pendiente al…** es el saldo en esa fecha, incluyendo facturas anteriores. La cantidad vencida forma parte de ese saldo. **Resultado estimado** resta a lo facturado el coste de producción del presupuesto y los gastos de empresa; su fórmula permanece visible.

**Ver facturas**, **Ver cobros**, **Ver gastos** y **Ver pendientes** conducen al conjunto correspondiente. Si consultas un mes anterior, la ficha conserva la situación de aquel momento y muestra cuándo llegaron los cobros posteriores. **Ver situación actual** permite salir expresamente de la consulta histórica.

![Resumen con cifras del periodo y saldos separados](simplificacion/resumen.png)

### Registrar un gasto o corregir una factura

En **Resumen mensual → Gastos y pagos → Añadir gasto**, introduce concepto, categoría, importe sin IVA, IVA y fecha. Si está pagado, activa la casilla y revisa la fecha real del pago. Abre **Más detalles y repetición mensual** cuando necesites proveedor, otro mes, otro vencimiento o una repetición. En el listado, **Ver / editar gasto** permite consultar también su total con IVA y vencimiento.

Para corregir una factura, usa **Facturas → Más opciones → Corregir factura → Datos y conceptos**. Cliente, dirección, fechas y conceptos se editan en un formulario. Pulsa **Aplicar y revisar**, comprueba el PDF y guarda la nueva versión o un borrador. Aplicar al formulario todavía no publica un PDF.

![Formulario inicial de gasto](simplificacion/nuevo-gasto.png)

![Formulario de datos de factura](simplificacion/campos-factura.png)

## Comprobación y límites

Se ejecutaron **46 pruebas automatizadas**, **5 comprobaciones Qt de presupuestos** y **10 de gestión**, todas superadas. Hay regresiones ejecutables para los casos históricos, filtros anuales, cobros parciales/completos, doble activación, retirada y edición sin pérdida de datos. Borradores, versiones, anticipos y almacenamiento siguen cubiertos por las pruebas existentes.

Se capturó la aplicación nativa a escalas efectivas del 125 %, 150 % y 200 %. A 200 % se usa desplazamiento vertical para acceder a las zonas inferiores; se comprobó que las ventanas y los diálogos caben en pantalla. No es una certificación de accesibilidad ni una prueba con todos los tamaños de monitor.

Las 14 huellas de archivos de `output/` permanecen iguales. Las muestras usadas en capturas son ficticias y están en `work/simplificacion-2026-10-07/demo-data/`. No hay cambios de esquema de datos ni nuevas dependencias.

Para ver los cambios, cierra la instancia anterior de la aplicación y abre **run.bat**. La prueba de 15–20 minutos con la administrativa sigue siendo el siguiente paso de aceptación: localizar una vencida, cobrar total y parcialmente, explicar cuánto queda, consultar un mes pasado y registrar un gasto. Permite ajustar el vocabulario y observar dudas reales.

[Comandos y evidencias de comprobación](comprobaciones.md) · [Reglas de cálculo y almacenamiento](gestion.md)
