# Calculadora de costes · Primera tanda

15 de diciembre de 2026

Los tres encargos finalizaron correctamente. OpenCode registró **0,00 USD** en total. Se utilizó OpenCode 2.5.1, ya instalado, desde tres terminales del proyecto en Orca 1.4.310. Cada proceso usó un catálogo aislado con un solo modelo, permisos de lectura acotados y delegación bloqueada. El código y los datos de trabajo de la aplicación quedaron fuera de los cambios.

| Encargo | Agente | Modelo efectivo | Esfuerzo | Entrada | Entrada de caché | Salida | Razonamiento | Coste |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Análisis funcional | OpenCode 2 · build | opencode/muse-ember-1.1-free | medium | 47.829 | 259.720 | 2.621 | 2.019 | 0,00 USD |
| Investigación de mercado | OpenCode 2 · build | opencode/deepseek-v4.1-flash-free | low | 31.494 | 68.096 | 1.572 | 8.859 | 0,00 USD |
| Auditoría técnica | OpenCode 2 · build | opencode/muse-ember-1.1-free | medium | 39.554 | 85.048 | 2.049 | 13.838 | 0,00 USD |

Las cifras son los contadores de tokens de cada sesión. El modelo y el esfuerzo coinciden en la sesión y en sus mensajes. Los tres procesos devolvieron código 0. El panel de Orca mostró un saldo de 2.500 créditos de ChatGPT Plus antes y durante la ejecución de la tanda.

## Análisis funcional

El recorrido actual empieza con un presupuesto guardado. Las líneas conservan su tarifa de origen cuando se actualiza el Excel. Desde el presupuesto se abre el editor de factura, que puede recuperar un borrador y reutilizar la ficha de cliente. La emisión guarda el PDF. Las correcciones conservan el número y publican una versión nueva. Los cobros se registran por separado y el resumen usa la factura vigente. [Flujo de presupuesto y factura](../src/calculadora_costes/ui.py#L771) · [Gestión y resumen](../docs/gestion.md)

| Decisión pendiente | Evidencia e impacto |
| --- | --- |
| Ciclo comercial del presupuesto | El flujo guarda, recupera y permite emitir desde un presupuesto guardado. Falta definir estados de envío y aceptación y si se admite facturación parcial o varias facturas para un mismo trabajo. [Flujo de emisión](../src/calculadora_costes/ui.py#L790) |
| Vigencia de tarifas | El histórico mantiene los precios aplicados. Conviene definir cuándo avisar de una diferencia entre la tarifa aplicada y la actual, por ejemplo, al recuperar una oferta antigua. [Catálogo y tarifas](../README.md#cambiar-las-tarifas-sin-programar) |
| Identidad del cliente | El presupuesto admite un nombre libre y la ficha comprueba duplicados cuando hay CIF/NIF. Una regla explícita para relacionar presupuestos, facturas y clientes reduciría los desdoblamientos. [Guardado del presupuesto](../src/calculadora_costes/ui.py#L771) · [Ficha de cliente](../src/calculadora_costes/business.py#L134) |
| Cierre mensual | La documentación indica que una revisión actualiza también la lectura de meses anteriores. Falta decidir si un mes cerrado debe conservar su cifra o recalcularse. [Resultado y revisiones](../docs/gestion.md#L35) |

La frecuencia y el impacto operativo de estas situaciones quedan pendientes de contrastar con el equipo que va a usar el programa.

## Auditoría técnica

Revisión estática. Las comprobaciones de regresión de la tabla quedan descritas para la segunda tanda.

| Prioridad | Hallazgo | Comprobación propuesta |
| --- | --- | --- |
| Alta | **Una versión de factura puede quedar en disco tras fallar su publicación.** La carpeta se mueve a destino antes de terminar la transacción SQLite. Si se produce una excepción posterior, SQLite revierte y el historial puede mostrar la carpeta de la revisión fallida. [Publicación del PDF](../src/calculadora_costes/invoice.py#L448) · [Transacción](../src/calculadora_costes/business.py#L154) · [Historial](../src/calculadora_costes/invoice.py#L529) | Forzar un fallo de confirmación de SQLite tras publicar una revisión y comprobar qué versión queda vigente y cuál aparece en el historial. |
| Alta | **Una factura vigente depende de conservar el JSON de la primera versión para aparecer en el listado.** El listado recorre los JSON raíz antes de consultar en SQLite la ruta vigente. Si falta ese archivo, puede omitir tanto la factura como su aportación al resumen. [Listado de facturas](../src/calculadora_costes/invoice.py#L501) | Conservar SQLite y la versión 2, retirar solo el JSON raíz en un entorno temporal y comprobar el listado. |
| Media | **Dos ediciones simultáneas pueden sobrescribir un borrador.** El guardado usa el mismo archivo y comprueba la revisión de la factura al recuperar el borrador, sin comparar revisiones del propio borrador. [Guardado](../src/calculadora_costes/invoice.py#L409) · [Recuperación](../src/calculadora_costes/invoice.py#L534) | Abrir dos copias del mismo borrador, guardar cambios distintos y comprobar si la aplicación advierte del conflicto. |
| Media | **Un coste extremo admitido por el catálogo puede fallar al redondear.** La validación admite decimales finitos sin límite superior. Un valor como 1E+30 puede lanzar InvalidOperation al cuantizar a céntimos. La acción de guardar el presupuesto captura errores aritméticos, así que la interfaz muestra un aviso cuando el guardado falla. [Validación de catálogo](../src/calculadora_costes/catalog.py#L62) · [Redondeo](../src/calculadora_costes/calculator.py#L38) · [Aviso al guardar](../src/calculadora_costes/ui.py#L771) | Pasar un coste finito fuera de rango por la importación y comprobar que el aviso identifica la fila y el campo. |

La auditoría señaló también la durabilidad de los cambios de nombre tras una pérdida de alimentación. Su efecto en el entorno Windows objetivo requiere una comprobación específica y queda como hipótesis.

## Investigación de mercado

Precios y funciones anunciados en las páginas españolas consultadas el 15 de diciembre de 2026.

| Producto | Precio de entrada publicado | Flujo comercial confirmado | Fuente |
| --- | --- | --- | --- |
| FacturaDirecta | Gratis con 100 facturas al año y hasta 10 clientes y 10 productos o servicios. Bronce cuesta 12 €/mes con pago anual o 15 €/mes con pago mensual, más IVA. | Presupuestos ilimitados. La comparativa incluye cobro en línea y conciliación. | [Precios oficiales](https://www.facturadirecta.com/pequenos-negocios/precios/) |
| Quipu | Starter a 17 €/mes, con promoción de 8,50 €/mes durante tres meses. La modalidad anual figura a 168 €/año. El tratamiento del IVA no se indica en la tabla consultada. | Facturas y presupuestos ilimitados en Starter. Solution anuncia conexión y conciliación bancaria. | [Planes oficiales](https://getquipu.com/es/plan-de-precios) |
| Holded | Light gratuito con 20 facturas al año. Starter desde 19 €/mes. Para empresas pequeñas, Basic cuesta 34 €/mes y anuncia 17 €/mes los tres primeros meses. Precios sin IVA. | Basic anuncia facturación ilimitada y pagos en línea. La tabla compara presupuestos y proformas. | [Planes oficiales](https://www.holded.com/es/precios) |
| STEL Order | Free a 0 €/mes. Lite a 24 €/mes con pago mensual o 20 €/mes con pago anual. | Free anuncia catálogo, presupuestos y facturación. La comparativa incluye cobros con tarjeta o PayPal y remesas SEPA según el plan. | [Planes oficiales](https://www.stelorder.com/precio/) |

La consulta del trabajador sobre FacturaDirecta encontró una redirección. La ficha se completó después con la página oficial de destino. Las cuatro páginas permiten comparar facturación general. La fórmula específica de preparación fija más coste unitario por tirada queda sin confirmar en esas fuentes.

Dos oportunidades para el producto local son conservar la trazabilidad del coste y el margen desde la oferta hasta el cobro, y facilitar que un taller use ese cálculo junto a su facturación habitual mediante exportaciones.
