# Registro de decisiones

## Confirmadas por el usuario

- 2026-09-26 — Proyecto en C:\Users\HPF\Desktop\repos\calculadora_costes.
- 2026-09-26 — Base de código y archivos loop antes de fase 0.
- 2026-09-26 — Objetivo final: aplicación instalable en Windows para presupuestos de encuadernación y facturas.
- 2026-09-29 — Desarrollar esta primera fase con productos y precios sintéticos en un Excel.
- 2026-09-29 — Incorporar y optimizar el logo facilitado por el usuario.
- 2026-09-29 — Reservar la generación de factura para la segunda fase, tras recibir su modelo.
- 2026-09-29 — Mejorar el plan cuando haya pasos que no encajen con el desarrollo actual.
- 2026-09-30 — Reproducir el diseño de las tres capturas aportadas, conservando la funcionalidad.

## Elecciones técnicas de esta entrega

- Python se conserva. La presentación pasa a Qt/PySide6 para reproducir tarjetas, tablas, controles y cabecera redondeados con controles nativos; los módulos de negocio se reutilizan.
- openpyxl lee XLSX. Qt muestra PNG y SVG; Pillow deja de ser una dependencia del proyecto.
- Estilos centralizados en theme.qss; ui_widgets.py reúne únicamente controles visuales compartidos.
- Ventana inicial y mínima de 1115 × 628 píxeles lógicos; sidebar de 188 y resumen de 280. Redimensionado por el control de la esquina, maximizar y mover desde la cabecera.
- La ventana usa una máscara nativa redondeada y un fondo opaco: evita las capturas inconsistentes observadas con la transparencia de ventana de Windows.
- Iconos SVG originales de Tabler con licencia MIT conservada. Fondo, ilustración vacía y monedas generados con Imagegen integrado, optimizados y documentados en assets/ui/.
- Las capturas de revisión usan 10 % para coincidir con la referencia; el ejemplo y las fórmulas conservan su configuración anterior del 25 %.
- El deslizador representa el porcentaje real en su escala 0–50. No se reproduce la posición incoherente del indicador de la imagen de referencia.
- Hoja Productos con ocho columnas: Código, Producto, Categoría, Unidad, Coste fijo (€), Coste unitario (€), Activo y Notas. Hoja Guía para instrucciones y ejemplo.
- Guardar presupuestos JSON con schema_version 1, identificador único, tarifas copiadas y totales comprobables. Escritura temporal + reemplazo atómico.
- Conservar archivos dañados y mostrar un aviso en el historial.
- Aplicar las tarifas del catálogo solo al añadir líneas. Una actualización no altera trabajos existentes.
- Crear HTML imprimible para el resumen interno. La futura factura tomará un presupuesto guardado como entrada.
- Conservar el logo original; preparar con Imagegen integrado y Sharp un PNG transparente 720 × 360. Azul de interfaz #3155A6.
- Incluir el Excel sintético en el repositorio; excluir presupuestos, preferencias, otros Excel/CSV y archivos de trabajo.
- Agrupar el plan en primera aplicación, factura, distribución Windows y validación real para respetar la segunda fase solicitada.

## Hipótesis provisionales de la simulación

- Fijo de preparación una vez por servicio y presupuesto.
- Coste variable por unidad de cada servicio.
- No se modelan páginas, tamaños o máquinas como factores independientes: se elige el servicio sintético correspondiente.
- Recargo sobre coste como opción inicial al 25 %; margen sobre venta como alternativa explícita.
- Redondeo Decimal HALF_UP a céntimos después de multiplicar cantidad; se conservan fracciones de céntimo en la tarifa.
- EUR y precio sin IVA. Clientes introducidos como texto, sin ficha fiscal.

## Decisiones anteriores sustituidas

- 2026-09-29 — Presentación Tkinter y visualización del logo mediante Pillow. Sustituidas por Qt/PySide6 el 2026-09-30 por la nueva referencia visual.
- 2026-09-26 — CSV y biblioteca estándar como prototipo sin dependencias. Sustituido por XLSX y las dependencias mínimas para Excel y logo.
- 2026-09-26 — Borrador de factura HTML provisional. Sustituido por resumen interno; la factura espera el modelo real.
- 2026-09-26 — Catálogo local excluido de Git. Se conserva para tarifas reales; el ejemplo sintético sí se incluye.

## Por confirmar

- Revisión del usuario sobre el editor y el reparto inicial de venta entre servicios y preparación.
- Serie real y siguiente número cuando se sustituyan los datos sintéticos.
- Tarifas, procesos incluidos, unidades y reglas reales de coste.
- Datos reales de los nuevos clientes; los del emisor proceden del modelo recibido.
- Windows objetivo, paquete autónomo, ubicación final de datos, copias y actualizaciones.

## 2026-09-30 — Factura y editor, versión 0.4.0

### Confirmado por el usuario

- Usar Factura A_FA260184.pdf como referencia del formato.
- Abrir un editor donde se vea y se pueda modificar la factura antes de generar el PDF.
- Guardar la factura resultante de esa edición, integrada en la aplicación existente.
- Numeración de demostración mientras se utilizan datos sintéticos.

### Implementado

- Reutilizar la estructura vectorial del modelo A4, su logo, tablas, título y etiquetas; eliminar datos variables y metadatos del ejemplo. La copia original con datos del cliente no se incorpora al repositorio.
- PyMuPDF, ya disponible en el equipo y ahora declarado como dependencia, sirve para inspección, generación y renderizado. Las fuentes variables son Arial y Microsoft Sans Serif de Windows, embebidas en el PDF.
- QGraphicsView muestra el PDF real en memoria y superpone zonas editables que comparten sus coordenadas. Qt proporciona los controles de edición; no se crea un frontal web ni un servicio adicional.
- El guardado definitivo emplea los bytes de esa vista previa. La huella de la edición se incluye en los metadatos del PDF; el historial comprueba además su SHA-256.
- PDF y JSON se escriben en una carpeta temporal y se publican juntos mediante renombrado. Cada número tiene su carpeta determinista y no admite reemplazo. Los borradores se guardan por presupuesto con el helper atómico existente.
- El precio de venta se distribuye proporcionalmente por servicio. Se conserva la cantidad y se representa la preparación como concepto de venta; absorbe los céntimos derivados de precios unitarios de cuatro decimales. El reparto es editable y la base inicial coincide con el presupuesto.
- IVA inicial 21 %, transferencia a 60 días, IBAN y datos del emisor proceden del modelo. IVA por tipo sobre la base agrupada, HALF_UP a céntimos; anticipos descontados del total con IVA. No se presentan como reglas definitivas de la empresa.
- Cliente: nombre del presupuesto; dirección, CIF/NIF y código vacíos para completar. No se copia el cliente del modelo. Nombre, dirección y CIF/NIF son necesarios para el guardado final.
- Serie DEMO-{year}-, contador local inicial 1 y cuatro dígitos. Número editable, confirmación al guardar; las ediciones definitivas posteriores se realizan mediante copias con otro número.
- Hasta 250 conceptos/notas, 30 páginas y cuatro tipos de IVA. Los conceptos se ajustan a su columna; los que superan una página deben dividirse. Texto fijo que no cabe: mensaje y conservación de la edición anterior, sin truncado.
- Se han generado y revisado artefactos de una y tres páginas. Las suites automatizadas anteriores no se han ejecutado en esta iteración.

## 2026-09-30 — Gestión 360, versión 0.5.0

### Confirmado por el usuario

- Beneficio libre, sin límite de 50 %; por ejemplo 300 %.
- Rojo suave para gastos y verde para beneficios; conservar el diseño corporativo.
- Historial de facturas que pueda editarse y rehacerse, fichas reutilizables, filtros y estado de pago.
- Las empresas reutilizables son **solo clientes a los que BJC factura**, respuesta explícita a la aclaración.
- Tercera pestaña de resumen mensual, cobrado/deuda, plazos 60/90/120, vistas agregadas/YTD y gastos de empleados/suministros/limpieza/alquiler. Libertad para diseñar el dashboard.

### Elecciones implementadas

- Retirar el deslizador limitado; campo libre y botones de ejemplo. Margen sobre venta sigue <100 % por su fórmula.
- Presupuestos / Facturas / Resumen mensual como navegación principal. Catálogo, presupuestos guardados y empresas como herramientas.
- SQLite de la biblioteca estándar para clientes, puntero a versión, cobros y gastos/pagos; céntimos enteros. Decimal para cálculo. Sin servicios ni dependencias nuevas.
- Rehacer conserva número, publica PDF/JSON inmutables y actualiza una versión vigente en transacción. Conservar originales, bloquear ediciones obsoletas y reducciones bajo lo cobrado. Sustituye la regla anterior de que toda edición final necesitase otro número.
- Duplicar sí crea otro número, fecha actual y sin trasladar cobros/anticipos. Los presupuestos originales permanecen inalterados.
- Pago derivado de movimientos fechados, no booleano independiente. Registrar saldo completo permite marcar pagada; corrección/retirada recupera el pendiente.
- Anticipos en el registro una sola vez. Exigir fecha al confirmar nuevos; antiguos sin fecha reducen deuda pero avisan y no se suman a ingresos de un mes inventado.
- Incluir gastos fijos en el dashboard, como permite la petición. Producción estimada desde el presupuesto vinculado, cobertura explícita y resultado orientativo. No inventar un reparto de gastos entre trabajos.
- Diferenciar base sin IVA de cobros/deuda con IVA. YTD suma flujos desde enero; cartera es saldo al corte. Previsión 120 días por vencimiento, junto a antigüedad y detalles.
- Repeticiones mensuales por ocurrencias únicas; cambiar desde un mes divide la serie y conserva meses previos/pagos. Editar una ocurrencia no altera el resto.
- Guardar/copiar los datos completos para respaldo, incluida la base SQLite. Mantener compatibilidad con los archivos anteriores sin reescribir sus PDFs.
- Verificación de la petición completa con 37 pruebas y 15 recorridos Qt, usando datos temporales. Capturas nativas y PDF rehecho revisados. Distribución Windows y aceptación real siguen después.

## 2026-09-30 — Botones de campos numéricos y fechas

- **Petición del usuario:** cambiar únicamente los botones nativos que desentonan con la interfaz; referencia visual del control de cantidad con − / +.
- **Implementación:** QSS compartido para QSpinBox y QDateEdit; reutilizar los controles Qt y sus rangos, calendario y teclado. No crear controles nuevos ni cambiar formularios o lógica.
- **Presentación:** cifra centrada, botones horizontales azul claro y desplegables de fecha con chevron azul; hover, pulsación, foco y deshabilitado coherentes con la aplicación.
- **Recursos:** tres variantes de los iconos Tabler existentes con color fijo para el render directo de QSS; misma licencia MIT.
- **Revisión:** cinco capturas de pantallas/diálogos y galería de controles con datos temporales, escala Windows 150 %. No se ejecutan suites automatizadas en esta iteración; se conserva la versión 0.5.0.
