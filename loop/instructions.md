# Instrucciones del loop

## Al empezar

1. Lee goal.md, plan.md, status.md, decision.md y las últimas entradas de failure.md y log.md.
2. Revisa el código y los archivos existentes antes de recrear algo.
3. Elige una tarea pendiente de la fase actual. La aplicación, rediseño, facturación y gestión mensual están implementados. Quedan revisión del usuario, distribución Windows y validación real.
4. Distingue decisiones del usuario, elecciones técnicas e hipótesis de negocio.
5. Mantén el enfoque Ponytail Lite: reutiliza los módulos existentes y añade lo necesario para completar el requisito.

## Durante el trabajo

- Trabaja en C:\Users\HPF\Desktop\repos\calculadora_costes.
- Usa datos sintéticos para desarrollo mientras no se autoricen datos reales.
- Conserva el logo original facilitado y sus recursos dentro de assets/brand/.
- El Excel sintético se incluye; los presupuestos, preferencias y tarifas reales se conservan localmente y no se versionan.
- No alteres presupuestos guardados al cambiar el catálogo.
- La factura usa templates/factura_base.pdf y datos del emisor del modelo. Los datos del cliente anterior no se reutilizan.
- Conserva la serie DEMO acordada mientras se trabaja con datos sintéticos; no uses la serie real sin el siguiente número confirmado.
- Guarda la versión editada y confirmada, mantén la correspondencia PDF/JSON y no sobrescribas números existentes.
- Usa borradores para ediciones pendientes. Editar/rehacer guarda otra versión del mismo número y conserva PDF anteriores/cobros. Duplicar emite un documento con otro número; solo una versión por número cuenta en los totales.
- Las empresas registradas son clientes a los que BJC factura. El proveedor de un gasto es una referencia; no crear un sistema de facturas de compra sin nueva petición.
- Cobros/pagos con fecha real, importes en céntimos, sin fechas futuras ni pagos mayores al saldo. Anticipos antiguos sin fecha: avisar y excluir de caja mensual hasta completar la fecha.
- Respetar las definiciones en docs/gestion.md: ventas/costes sin IVA, cobros/deuda con IVA, deuda como saldo a fecha y resultado orientativo con cobertura de coste conocida.
- Conservar las ocurrencias anteriores y sus pagos al modificar una repetición de gastos. No añadir muestras financieras a los datos de uso.
- Conserva una comprobación ejecutable pequeña y pertinente para cambios funcionales.
- Mantén mensajes claros, navegación por teclado y botones accesibles dentro de la ventana.
- Presentación en ui.py, ui_widgets.py, invoice_ui.py, management_ui.py y theme.qss. Reutiliza la geometría PDF de invoice.py, el registro SQLite de business.py y las definiciones de finance.py.
- Para otro ajuste visual, consulta docs/references/ y design-qa.md; compara capturas del mismo estado, viewport y escala.
- Distingue la revisión visual actual de los resultados históricos de pruebas. Ejecuta pruebas automatizadas cuando el usuario solicite comprobar o verificar la implementación.
- No instales herramientas ni añadas procesos periódicos por el mero hecho de trabajar con un loop.

## Al cerrar una iteración

1. Actualiza status.md con entregables, comprobaciones y límites.
2. Marca únicamente tareas realmente completadas en plan.md; la revisión del usuario no se da por hecha.
3. Añade una entrada fechada a log.md.
4. Registra decisiones y fallos sin borrar la historia.
5. Documenta la siguiente tarea y las entradas externas necesarias.
6. Finaliza la iteración tras entregar su resultado. No repitas indefinidamente intentos sin nueva evidencia.

## Comprobación de referencia

El ejemplo EN001 × 4.000 debe producir coste 7.495,00 €, beneficio 1.873,75 € y precio 9.368,75 € con 25 % sobre coste o 20 % de margen. Para igualar la captura de referencia, con 10 % sobre coste produce beneficio 749,50 € y precio 8.244,50 €. Véase docs/comprobaciones.md.

Con 300 % sobre coste: beneficio 22.485,00 € y venta 29.980,00 €. Ejecutar también scripts/check_management_gui.py al verificar cambios de gestión; siempre usa datos temporales salvo carpeta work de revisión elegida expresamente.
