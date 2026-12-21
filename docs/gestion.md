# Gestión del negocio — versión 0.5.0

Esta página conserva las reglas y la entrega del 30/09/2026. Para los nuevos recorridos y nombres de botones, consulta [Simplificación de uso — 0.6.0](simplificacion.md). Las definiciones de importes y las reglas de almacenamiento se mantienen.

**30/09/2026.** Implementación local Windows sobre la aplicación Qt existente. El usuario confirma que las empresas reutilizables son **clientes a los que BJC factura**. Se conserva la serie DEMO.

## Qué se ha añadido

- Beneficio libre sobre coste, incluyendo 300 % y superiores. El margen sobre venta conserva su límite matemático inferior al 100 %.
- Costes y deuda en rojo suave; cobros y resultado positivo en verde; estilo azul corporativo conservado.
- Empresas cliente con CIF/NIF, dirección, código, email, teléfono, forma de pago y plazo editable. Desplegables en presupuesto y factura; ficha guardable desde el editor.
- Facturas como segunda pestaña principal: filtros de cliente, mes de emisión, estado y búsqueda por número/nombre/CIF. Totales del conjunto filtrado.
- Versiones de un mismo número, borradores de revisión, PDF anteriores, duplicación con número nuevo y apertura de carpetas.
- Cobros parciales/completos, fechas reales, corrección/retirada de movimientos y anticipos. Marcar pagada registra el saldo pendiente a la fecha elegida.
- Resumen mensual como tercera pestaña, con vista YTD, evolución, desglose por empresas, deuda vencida, antigüedad, vencimientos a 120 días y detalles de facturación/cobros.
- Gastos de empleados, luz, agua, limpieza, alquiler y otros; IVA, fecha, vencimiento, pagos parciales y repetición mensual. Editar este mes, cambiar desde un mes elegido, detener repetición y archivar sin borrar pagos.

## Definiciones de los importes

| Métrica | Regla | IVA / periodo |
| --- | --- | --- |
| Facturado | Suma de bases de facturas vigentes emitidas en el periodo | Sin IVA; fecha de emisión |
| Cobrado | Movimientos recibidos y anticipos con fecha real en el periodo | Con IVA; fecha del cobro |
| Por cobrar | Total con IVA menos movimientos recibidos hasta la fecha de corte | Con IVA; saldo, no suma mensual |
| Deuda vencida | Parte del saldo cuya fecha de vencimiento es anterior al corte | Con IVA; incluida en Por cobrar |
| Gastos de empresa | Bases de gastos asignados al periodo y fechados hasta el corte | Sin IVA; mes del gasto |
| Producción estimada | Coste del presupuesto vinculado, copiado al crear la factura | Sin IVA; emisión de la factura |
| Resultado estimado | Facturado − producción estimada − gastos de empresa | Sin IVA; mes o YTD |
| Gastos pagados | Pagos de gastos con fecha real en el periodo | Con IVA; fecha del pago |
| Cobros menos pagos de gastos | Cobrado − gastos pagados | Con IVA; movimiento registrado |
| Gastos por pagar | Total de gastos fechados hasta el corte menos pagos hasta el corte | Con IVA; saldo |

El corte es el último día del mes elegido, o hoy si ese cierre aún es futuro. YTD empieza el 1 de enero y conserva el mismo corte. El saldo de deuda no se suma de mes en mes. La previsión agrupa deuda pendiente por vencimiento en 0–30, 31–60, 61–90 y 91–120 días desde el corte. La deuda ya vencida se muestra en antigüedad y vencidos.

El resultado es una **estimación basada en los presupuestos**, no un beneficio contable definitivo. La cobertura indica facturas con coste conocido; si falta un presupuesto antiguo se muestra qué parte queda incompleta. Cambiar cantidades o precios en la factura no reescribe el coste del presupuesto original. Las revisiones corrigen los datos de la factura vigente también en las vistas de meses anteriores.

El movimiento mostrado comprende los cobros y los pagos de gastos registrados. No es saldo de banco y no representa pagos de producción, amortizaciones u otros movimientos que no se hayan registrado. Los costes fijos se incorporan al resumen; no se reparte automáticamente el alquiler o las nóminas entre pedidos.

### Anticipos y estado de cobro

La deuda usa el **total con IVA antes de restar anticipos**, y descuenta cada anticipo una sola vez como movimiento. El PDF mantiene su casilla de anticipo y su total restante. Una factura nueva con anticipo requiere confirmar su fecha real en el editor. La fecha puede corregirse desde Cobros; cambiar el importe requiere editar la factura para conservar la correspondencia con el PDF.

Una factura antigua con anticipo sin fecha se importa como movimiento **Sin fecha**: reduce deuda, queda identificado en el panel y no inventa un ingreso mensual. Su fecha se puede completar desde Cobros. Se rechazan cobros/pagos con fecha futura, importes superiores al saldo y revisiones con un total inferior a lo cobrado.

Estados: Pagada si el saldo es cero; Vencida si queda saldo pasado el vencimiento; Parcial si hay cobros y el saldo aún no está vencido; Pendiente en los demás casos. **Por cobrar** incluye pendientes, parciales y vencidas.

### Clientes y recurrencias

El CIF/NIF agrupa el historial de una misma empresa, incluidas facturas emitidas antes de registrar su ficha. Sin CIF se usa su nombre. Editar una ficha no reescribe automáticamente facturas previas; el editor conserva sus datos hasta seleccionar la empresa de nuevo.

Las repeticiones generan una ocurrencia única por mes. Se usa el día de vencimiento, limitado al último día del mes. Las ocurrencias futuras son previsiones. **Cambiar mensual** divide la serie desde el mes elegido; los meses anteriores y sus pagos permanecen. Se impiden cambios de serie que afectarían a meses ya pagados. **Detener mensual** conserva hasta el último mes indicado. **Archivar** oculta solo esa ocurrencia y requiere retirar sus pagos previamente.

## Almacenamiento y compatibilidad

- `gestion.sqlite3` contiene clientes, cobros, gastos/pagos y el puntero a la versión vigente. Importes monetarios en céntimos enteros; cálculos fiscales/beneficio con Decimal. SQLite es biblioteca estándar, sin servicios ni dependencias nuevas.
- La primera versión permanece en `facturas/Factura_…/factura.pdf` y `factura.json`. Las siguientes van a `versiones/v0002/`, `v0003/`, etc.; ninguna sobrescribe los PDF anteriores.
- Una transacción bloquea la publicación/cobros, comprueba la versión de partida y actualiza el puntero después de publicar PDF y JSON juntos. Un editor antiguo no puede sustituir una revisión posterior.
- El historial comprueba huellas PDF/JSON. Los archivos dañados se conservan y se excluyen con aviso; el resumen también avisa de esa cobertura incompleta.
- Los documentos anteriores se registran al consultarlos, sin reescribir sus archivos. Los presupuestos de esquema 1 siguen siendo compatibles.
- Borradores nuevos por presupuesto y borradores de revisión por documento, accesibles desde **Facturas → Borradores**. Los borradores no cuentan en los totales.
- Copia de seguridad: cerrar la aplicación y copiar la carpeta de datos completa, incluida la base SQLite, además del catálogo Excel usado. No basta con copiar solo los PDF.

## Auditoría del objetivo completo

| Petición | Implementación | Evidencia vigente |
| --- | --- | --- |
| Beneficio libre, por ejemplo 300 % | Campo sin deslizador limitado; accesos rápidos opcionales | Test `test_unlimited_markup_and_margin_boundary`; captura presupuesto |
| Asociación rojo gastos / verde beneficio | Resumen de coste rojo; tarjetas gastos/deuda rojas y resultado según signo | Presupuesto, dashboard, gastos revisados |
| Histórico editable y regenerable | Facturas; editar mismo número, archivo de versiones, borradores, duplicar | Pruebas de versiones/edición/cobros y recorrido Qt |
| Fichas reutilizables y desplegable | Empresas cliente, presupuesto, editor y Guardar/editar ficha | Contactos y autofill fiscal/plazos ejecutados en Qt |
| Visión global y filtros por empresas | Tabla con cliente/mes/estado/búsqueda y totales | Cuatro facturas de revisión, filtros Qt y tabla inspeccionada |
| Marcar pagada o pendiente | Registro de saldo completo; parcial, corrección y retirada | Recorrido Qt y regresiones de importes/fechas |
| Tercera pestaña mensual/YTD | Seis indicadores, gráfico anual y detalle de facturas/cobros | Mes frente a cobro posterior y deuda histórica comprobados |
| Plazos de pago 60/90/120 | Ficha/plazo libre, fecha de vencimiento y previsión 120 días | Tests de vencimientos y controles 90/120 ejecutados |
| Gastos fijos en visión del negocio | Cinco categorías solicitadas + Otros; pagos y recurrencia | Cinco gastos Qt, cambios de serie y resultado calculado |
| Conservar diseño existente | Qt, fondo, logo, colores, tarjetas y controles compartidos | Capturas nativas a 1115×628 lógicos, escala 150 % |
| Plan y loop completos | Quince tareas de la iteración y registros actualizados | `loop/plan.md`, `status.md`, `decision.md`, `failure.md`, `log.md`, `goal.md`, `instructions.md` |

**Resultado de ejecución:** 37 pruebas automatizadas, 5 recorridos Qt anteriores y 10 de gestión, superados. Los datos de prueba son sintéticos y se guardan en directorios temporales o `work/management-review/`. No se incorporan muestras de revisión a los datos de uso de la empresa.

## Capturas de la implementación

![Facturas y cobros](gestion/facturas.png)

![Resumen del mes](gestion/resumen.png)

![Gastos de empresa](gestion/gastos.png)

![Editor con emisión siempre visible](gestion/editor.png)

Se revisaron también presupuesto con 300 %, empresas, cartera, diálogos de cobros/gastos/ficha, versiones, borradores y PDF rehecho. Ejemplo de septiembre: facturado 13.244,50 € sin IVA; cobrado 10.975,85 €; deuda 6.199,50 €; vencido 1.149,50 €; gastos de empresa 5.145,00 € sin IVA. El PDF revisado conserva el formato del modelo y los cambios de concepto.

La distribución sin Python y la aceptación con datos reales siguen en las fases posteriores del plan.
