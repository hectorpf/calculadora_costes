# Registro de fallos

Las entradas anteriores a esta fase indicaban que el prototipo aún no se había ejecutado. Las incidencias detectadas durante la primera implementación se registran a continuación.

## 2026-09-29 — Excel sin dimensión de filas

- **Tarea:** cargar el catálogo exportado.
- **Síntoma:** el lector comparaba max_row con un entero y fallaba cuando openpyxl devolvía None.
- **Causa confirmada:** el XLSX exportado no siempre incluye una dimensión de hoja utilizable en modo de lectura.
- **Corrección:** comprobar max_row solo si existe; mantener además el límite de filas al recorrerlas.
- **Resultado:** el catálogo real de 20 productos carga correctamente; prueba automatizada superada.
- **Estado:** resuelto.

## 2026-09-29 — Botones inferiores fuera del área visible

- **Tarea:** revisar la ventana en Windows con escalado 150 %.
- **Síntoma:** el resumen solicitado superaba la altura disponible y algunos controles quedaban cortados.
- **Causa confirmada:** tamaños y espacios del formulario original demasiado grandes para la ventana.
- **Corrección:** compactar tarjetas y resumen, reservar espacio para el estado y adaptar la tabla de servicios.
- **Resultado:** guardar, resumen y factura quedan dentro del panel incluso a 1120 × 620; pantallas revisadas visualmente.
- **Estado:** resuelto.

## 2026-09-29 — Captura de revisión con coordenadas incorrectas

- **Tarea:** obtener evidencia visual de nuestra ventana.
- **Síntoma:** las coordenadas virtuales de Tk y los píxeles físicos de Windows no coincidían; la captura de pantalla dependía además del foco.
- **Corrección:** capturar directamente el identificador de nuestra ventana con Pillow.
- **Resultado:** capturas de presupuesto y catálogo completas y verificadas; los archivos de revisión anteriores se sustituyeron.
- **Estado:** resuelto.

## 2026-09-29 — Archivo guardado con metadatos inválidos

- **Tarea:** endurecer la reapertura de presupuestos.
- **Síntoma reproducido en comprobación:** fecha ausente o incorrecta, cliente de tipo inválido o código de servicio nulo podían impedir construir el historial.
- **Corrección:** validar metadatos, identificación y campos del servicio al leer; registrar el error y conservar el archivo.
- **Resultado:** casos dañados omitidos sin bloquear el historial; pruebas superadas.
- **Estado:** resuelto.

## 2026-09-30 — Recortes al trasladar el diseño a Qt

- **Síntoma:** bordes inferiores de los campos, texto del historial en la navegación y encabezados de tabla quedaban recortados en la primera composición.
- **Causa:** alturas y márgenes de tarjetas incompatibles con las medidas mínimas de los controles nativos.
- **Corrección:** ajustar márgenes, ancho de navegación, alturas de campos y columnas; fijar una ventana mínima de 1115 × 628.
- **Evidencia:** capturas y comparaciones finales completas en docs/design-review/.
- **Estado:** resuelto.

## 2026-09-30 — Captura de ventana transparente

- **Síntoma:** algunas capturas Qt perdían recursos estáticos al combinarlas; PrintWindow y captura de pantalla devolvían una imagen negra para la ventana transparente.
- **Causa observada:** incompatibilidad del mecanismo de captura con la ventana translúcida. No se atribuye a un fallo del cálculo ni del guardado.
- **Corrección:** sustituir la transparencia del contenedor por una máscara redondeada nativa, conservar el fondo visual y capturar los widgets Qt como PNG opaco, tras permitir el repintado. Para la evidencia final se usa una instancia nueva por pantalla, evitando los recursos estáticos incompletos al repetir capturas sobre una sola ventana.
- **Evidencia:** comparaciones finales con logo, cabecera, navegación y las tres páginas completos.
- **Estado:** resuelto para la revisión del proyecto.

## Plantilla para nuevas incidencias

- Fecha y tarea.
- Pasos para reproducir y resultado obtenido.
- Resultado esperado.
- Causa confirmada o hipótesis.
- Corrección intentada y evidencia.
- Estado y siguiente paso.

## 2026-09-30 — Inspección de bloques PDF con imágenes

- **Tarea:** extraer posiciones y fuentes de la factura modelo.
- **Síntoma:** la exportación diagnóstica a JSON falló porque un bloque de imagen contenía bytes.
- **Corrección:** excluir imagen y máscara del informe textual; renderizar por separado la página completa y conservar el logo dentro de la plantilla PDF.
- **Resultado:** modelo inspeccionado con texto, coordenadas y imagen renderizada.
- **Estado:** resuelto; no afectó a documentos del usuario.

## 2026-09-30 — Número de ejemplo fuera del ancho de la plantilla

- **Tarea:** preparar un ejemplo de varias páginas.
- **Síntoma:** DEMO-MULTIPAGINA excedía la casilla de número a la tipografía del modelo; el render lo rechazó.
- **Corrección:** usar DEMO-MP-01 en ese ejemplo y conservar la validación de ancho en el editor. No reducir ni cortar silenciosamente el texto.
- **Resultado:** documento de tres páginas generado y revisado; la serie normal DEMO-2026-0001 cabe en la plantilla.
- **Estado:** resuelto para el ejemplo; límite documentado.

## 2026-09-30 — Fechas recortadas en la tabla global

- **Síntoma:** las columnas Fecha/Vence mostraban el año con puntos suspensivos en la ventana mínima.
- **Causa:** ancho de columna insuficiente para texto y padding de Qt a escala 150 %.
- **Corrección:** columnas de 98/100 píxeles lógicos, tooltip de texto completo en todas las celdas.
- **Evidencia:** captura final de Facturas con fechas completas. Nombres extensos pueden abreviarse; se conservan completos en datos y tooltip.
- **Estado:** resuelto.

## 2026-09-30 — Apertura del editor y formularios largos

- **Síntoma:** el zoom inicial desplazaba la cabecera; los nuevos controles de cliente/plazo dejaban la emisión fuera de vista. El formulario de gastos excedía la altura disponible.
- **Corrección:** anclaje del visor sin desplazamiento al redimensionar, apertura en Página y arriba; ficha desplazable y acciones de generación fijas. Formulario de gastos desplazable con Guardar/Cancelar visibles.
- **Evidencia:** captura final del editor con hoja completa y botón de versión visible; diálogo de gastos dentro de la altura de pantalla.
- **Estado:** resuelto.

## 2026-09-30 — Captura que esperaba confirmación de cierre

- **Síntoma:** el proceso de revisión se detenía después de capturar un presupuesto sintético sin guardar.
- **Causa:** el cierre automático encontraba el aviso de descarte de cambios.
- **Corrección:** vaciar únicamente las líneas sintéticas de la instancia de revisión antes de salir; la protección de datos de la aplicación permanece activa.
- **Evidencia:** las capturas por procesos separados terminan y las 10 comprobaciones Qt superan sus recorridos.
- **Estado:** resuelto; sin cambios en datos del usuario.

## 2026-09-30 — Preservar correcciones de anticipo y reintentos de pago

- **Riesgo detectado en revisión:** rehacer podía recuperar la fecha antigua del anticipo; un fallo al registrar el pago de un gasto ya creado podía provocar otro gasto al reintentar.
- **Corrección:** recuperar fecha/nota vigente del movimiento al editar; conservar el identificador del gasto creado y registrar solo su saldo pendiente al reintentar.
- **Evidencia:** regresión de fecha/nota de anticipo, cobro anterior a emisión y recorrido Qt de fallo simulado/reintento sin duplicado.
- **Estado:** resuelto y comprobado.

## 2026-09-30 — Espacio de texto en el control de año

- **Síntoma en la primera captura del ajuste visual:** el año no se veía al colocar botones − / + a ambos lados del campo de 90 píxeles.
- **Causa:** padding lateral añadido al espacio que QSpinBox ya reserva para ambos botones; el editor interno quedaba sin anchura.
- **Corrección:** padding cero en QSpinBox, manteniendo cifra centrada y botones nativos estilizados.
- **Evidencia:** captura final de Resumen mensual y galería en work/controls-review/ con 2026 completo, a escala 150 % y sin aumentar la anchura del control.
- **Estado:** resuelto mediante revisión visual; sin cambios funcionales o de datos.
