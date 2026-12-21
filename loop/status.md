# Estado del proyecto

**Estado:** gestión del negocio implementada en la aplicación local Windows. Presupuestos, facturas, clientes, cobros y resumen mensual/YTD con gastos disponibles.  
**Actualizado:** 2026-09-30. **Versión:** 0.5.0.

## Iteración actual: ajuste visual de controles completado

- Petición limitada al aspecto de los botones numéricos y de fecha, tomando como referencia el control de cantidad existente.
- Año y plazos con botones horizontales − / +, fondo azul claro, bordes suaves y cifra centrada. Fechas con desplegable plano y flecha azul.
- Estilo común en theme.qss: alcanza el resumen mensual, empresas cliente, editor de factura, gastos y cobros/pagos. Tres variantes de los SVG existentes; ninguna dependencia nueva.
- Revisión visual de cinco pantallas/diálogos y controles normales, mínimos, máximos y deshabilitados a escala Windows 150 %. Capturas en work/controls-review/.
- Cambio de presentación: lógica, rangos, datos, PDF y estructura de pantallas conservados. Revisión sobre copias temporales de las muestras sintéticas.
- No se han añadido ni ejecutado pruebas automatizadas en esta iteración. Los resultados siguientes pertenecen a la entrega anterior.

## Entrega anterior: gestión 360 completada

- Beneficio libre sobre coste (300 % comprobado); límite visual de 50 % eliminado. Costes y gastos en rojo suave, cobros y resultados positivos en verde.
- Navegación principal Presupuestos / Facturas / Resumen mensual; herramientas de catálogo, presupuestos guardados y empresas cliente.
- Clientes reutilizables con datos fiscales/contacto y plazos 60/90/120 días o personalizados. El usuario confirma que son clientes a los que BJC factura.
- Desplegable para presupuesto/factura y ficha guardable desde el editor.
- Facturas con filtros, búsqueda y totales; edición del mismo número por versiones, originales conservados, copias con número nuevo y borradores de revisión.
- Cobros parciales/completos, fecha real, marcar pagada, corregir/retirar movimientos, anticipos sin duplicación y conservación de cobros al rehacer.
- Resumen mensual/YTD: facturado, cobrado, deuda, vencido, gastos, resultado estimado, evolución anual, antigüedad y previsión a 120 días. Detalles de facturación, cobros, empresas y facturas pendientes.
- Gastos empleados/luz/agua/limpieza/alquiler/otros con IVA, vencimiento, pagos, repetición mensual, edición por mes o desde un mes, detención y archivo.
- SQLite local con céntimos enteros y transacciones. JSON/PDF anteriores compatibles y verificables; ninguna dependencia nueva.
- Editor abre la hoja completa y mantiene el botón de generación siempre visible. Formularios largos desplazables y fechas completas en las tablas.
- README y docs/gestion.md incluyen uso, métricas, persistencia, copia de seguridad y auditoría de todas las peticiones.

### Comprobaciones de la entrega de gestión

- 37 pruebas automatizadas superadas: las 19 anteriores y 18 de gestión. Versionado, borradores, pagos, límites, importación antigua, anticipos, fechas, YTD, gastos y recurrencias incluidos.
- 5 recorridos del script Qt existente y 10 nuevos de gestión superados con datos temporales.
- Capturas revisadas a 1115×628 lógicos, escala 150 %: presupuesto 300 %, facturas, resumen, cartera, gastos, clientes y diálogos/editor/PDF.
- Factura v2 generada desde Qt; PDF anterior intacto, cobros conservados y una sola versión contabilizada. Mismo formato del modelo.
- Documento previamente presente en output comprobado sobre una copia temporal: PDF/JSON válido y huellas originales conservadas.
- Muestras en work/management-review/; capturas publicadas en docs/gestion/. No se añaden muestras financieras de revisión al historial del usuario.

### Límites y siguiente fase

- Resultado orientativo: producción estimada del presupuesto original y gastos introducidos; cobertura incompleta señalada. Cobros menos pagos de gastos no equivale a saldo bancario.
- Gastos fijos incluidos en el dashboard; no se reparte automáticamente alquiler/nóminas entre pedidos.
- Serie DEMO y catálogo sintético; sin aceptación de tarifas/reglas reales ni piloto con la empresa.
- Siguiente fase: distribución Windows sin Python y aceptación con datos reales. El objetivo de esta iteración está completo; no se presenta el instalador como entregado.

---

## Registro histórico: entrega 0.4.0

## Entregado

- Catálogo Excel de 20 servicios sintéticos; cálculo, presupuestos, historial y resumen interno.
- Interfaz Qt con el rediseño de las tres referencias y recursos corporativos.
- Plantilla factura_base.pdf preparada desde Factura A_FA260184.pdf: A4, logo, tablas oliva y etiquetas del modelo. Sin datos del cliente anterior ni importes.
- Datos del emisor y condiciones iniciales incorporados a config/empresa.json.
- Generar factura habilitado tras guardar el presupuesto; editor sobre la hoja real.
- Edición de cliente, textos, conceptos, cantidades, precios, IVA, fechas, pago y anticipos. Añadir/quitar/ordenar líneas; zoom, guías y edición con teclado.
- Total de venta inicial igual al presupuesto; preparación y ajuste de redondeo como conceptos editables, sin mostrar costes internos ni beneficio.
- Serie DEMO confirmada por el usuario; propuesta automática de siguiente número y edición manual.
- Borradores recuperables sin emisión de PDF; aviso al cerrar con cambios.
- PDF de los bytes de la vista previa confirmada y JSON de los datos editados, publicados juntos sin sobrescribir un número existente.
- Historial de facturas, apertura de PDF/carpeta y creación de copia editable con otro número.
- requirements.txt y pyproject.toml incluyen PyMuPDF, ya instalado en este equipo.
- README, documentación de facturación, procedencia de plantilla y archivos loop actualizados.

## Evidencia de esta iteración

- Modelo de una página inspeccionado y renderizado; reconstrucción del ejemplo comparada visualmente con el original.
- Editor Qt abierto; campos de dirección, CIF/NIF, código cliente y concepto editados sobre la hoja.
- Borrador guardado y recuperado; PDF generado desde el editor y datos finales leídos con correspondencia de huellas.
- Ejemplo DEMO: 4.000 libros EN001 al 10 %, base 8.244,50 €, IVA 1.731,35 € y total 9.975,85 €. El concepto editado se conserva.
- Documento adicional de 17 conceptos largos: tres páginas renderizadas y revisadas, cuatro tipos de IVA, anticipo de 100 € y total 17.163,62 €.
- Captura en docs/preview_factura.png; muestra en docs/factura_demo.pdf y su render en docs/factura_demo.png. Detalle en docs/facturacion.md.
- Los ejemplos se guardan en work/; output/ no contiene datos de demostración añadidos al historial.

## Comprobaciones anteriores a gestión 360

Las 19 pruebas del motor y cinco recorridos GUI corresponden a la primera entrega con Tkinter. No se han ejecutado suites automatizadas en esta iteración. La comprobación Qt existente se ha ajustado a la habilitación del botón de factura. No se presenta la revisión de artefactos como una nueva suite superada.

## Siguiente paso previsto en 0.4.0

Revisión del editor por el usuario. La siguiente fase de desarrollo es distribución Windows; después, aceptación con datos reales y confirmación de la serie real y las reglas definitivas.

## Límites registrados en 0.4.0

- Servicios, precios y clientes de demostración sintéticos; serie DEMO.
- La estructura gráfica del PDF procede del modelo. Las métricas de fuentes variables pueden presentar pequeñas diferencias entre versiones de Windows.
- El reparto inicial de venta y cálculo fiscal son editables y quedan pendientes de aceptación con la empresa.
- Máximo 250 conceptos/notas, 30 páginas y cuatro tipos de IVA; datos que no caben se rechazan sin truncar.
- Ejecución con Python y dependencias. El instalador y la prueba en un equipo limpio corresponden a fase 3.
