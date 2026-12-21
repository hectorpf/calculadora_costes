# Objetivo del loop

Completar una aplicación local instalable en Windows para BJC DOVIER SL que permita mantener tarifas en Excel, presupuestar, facturar, reutilizar clientes y controlar cobros, deuda y gastos por mes.

## Resultado final

Una persona sin conocimientos de programación puede:

1. Cambiar productos y costes en una hoja de cálculo.
2. Crear trabajos con uno o varios servicios y cantidades como 4.000 libros.
3. Entender el coste fijo, el coste variable, el beneficio en euros, el porcentaje y el precio.
4. Guardar y recuperar presupuestos conservando las tarifas utilizadas.
5. Revisar y editar la factura sobre su hoja, con el logo y formato de la empresa, antes de generar y guardar el PDF final.
6. Reutilizar fichas de clientes y plazos, editar/rehacer facturas conservando sus versiones y seguir cobros parciales/completos.
7. Consultar el negocio por mes/YTD, registrar gastos de empresa y entender lo facturado, recibido, pendiente y vencido.
8. Instalar la aplicación en Windows y conservar sus datos al actualizar.

## Entrega actual — Gestión del negocio

Excel sintético, interfaz corporativa, cálculo, presupuestos e historial están implementados. La factura conserva el modelo recibido y su editor previo al PDF. La versión 0.5.0 incorpora clientes, versiones, cobros, gastos y resumen mensual/YTD. El usuario ha confirmado la serie DEMO mientras se utilizan datos sintéticos.

## Iteración actual — Ajuste visual de controles

Unificar únicamente el aspecto de los botones numéricos y de fecha con el control de cantidad aportado como referencia. Año y plazos con − / + horizontales; fechas con flecha azul plana. Aplicado mediante el estilo Qt compartido, con capturas revisadas en work/controls-review/. No cambia el funcionamiento de la versión 0.5.0.

## Entrega anterior — Gestión 360, versión 0.5.0

Beneficio libre, gastos en rojo, clientes reutilizables, historial de facturas editable por versiones, cobros y resumen mensual/YTD con gastos de empresa. Todas las peticiones de esta iteración están implementadas y comprobadas. Las empresas son clientes a los que BJC factura, según respuesta explícita del usuario. Auditoría en docs/gestion.md y evidencias en status.md.

Se conservan el formato del PDF, la serie DEMO y el diseño Qt. La distribución Windows y la aceptación de reglas reales permanecen en las siguientes fases del proyecto.

## Reglas de desarrollo

Coste por servicio = fijo de preparación + coste unitario × cantidad. El fijo se suma una vez por servicio y presupuesto. Se ofrecen recargo sobre coste y margen sobre venta, con presupuestos en EUR sin IVA. La factura usa venta, calcula IVA por tipo y resta anticipos; todos sus conceptos se pueden revisar antes del guardado.

Son hipótesis explícitas para esta simulación. No convierten los precios ficticios, los procesos incluidos ni las futuras reglas de facturación en decisiones reales de la empresa.
