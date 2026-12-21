# Revisión del rediseño

final result: passed

Fecha: 2026-09-30. Alcance: fidelidad visual de las tres pantallas de la aplicación nativa Qt respecto a las imágenes recibidas. No es una nueva ejecución de las pruebas funcionales.

## Fuente y entorno

| Pantalla | Referencia conservada | Captura de la aplicación |
| --- | --- | --- |
| Nuevo presupuesto | [presupuesto.png](docs/references/presupuesto.png) | [preview_presupuesto.png](docs/preview_presupuesto.png) |
| Productos y tarifas | [catalogo.png](docs/references/catalogo.png) | [preview_catalogo.png](docs/preview_catalogo.png) |
| Presupuestos guardados | [historial.png](docs/references/historial.png) | [preview_historial.png](docs/preview_historial.png) |

Las referencias son las tres capturas aportadas por el usuario, copiadas sin modificar desde los archivos codex-clipboard-8dcf3171…, codex-clipboard-4267e40c… y codex-clipboard-d13e7259… de su carpeta temporal.

- Fuente: 1672 × 941 píxeles por imagen.
- Ventana Qt: 1115 × 628 píxeles lógicos, DPI 150 %; captura resultante 1673 × 942 físicos.
- Python 3.14.2, PySide6 6.11.2, Windows.
- Cada captura final procede de una instancia nueva de la aplicación y una carpeta de datos temporal. Se permite el repintado antes de capturar los widgets Qt como PNG opaco. Esto evita los artefactos observados al volver a capturar consecutivamente la misma ventana.
- La comparación normaliza únicamente el píxel de redondeo de dimensiones con Sharp. No se cambian los elementos ni los datos de la interfaz.
- En presupuesto se usa EN001 × 4.000 y 10 % sobre coste, como la fuente. El valor inicial del ejemplo continúa siendo 25 %. Catálogo sin filtro e historial sin registros.

## Evidencia conjunta

La fuente aparece arriba y la aplicación abajo en las vistas completas. En los detalles, la fuente está a la izquierda y la aplicación a la derecha.

| Pantalla | Comparación completa | Detalle inspeccionado |
| --- | --- | --- |
| Presupuesto | [Comparación](docs/design-review/presupuesto-comparison.png) | [Resumen, beneficio y acciones](docs/design-review/presupuesto-detail.png) |
| Catálogo | [Comparación](docs/design-review/catalogo-comparison.png) | [Filtros y encabezados de tabla](docs/design-review/catalogo-detail.png) |
| Historial | [Comparación](docs/design-review/historial-comparison.png) | [Ilustración y mensaje vacío](docs/design-review/historial-detail.png) |

También se inspeccionaron en las vistas completas la cabecera, el logo, la navegación, los campos del trabajo, la cantidad y la tabla de servicios. Las comparaciones corresponden al código final entregado.

## Cobertura visual

| Dimensión | Evaluación |
| --- | --- |
| Composición | Cabecera de 30 píxeles lógicos, sidebar de 188 y resumen de 280. Tarjetas y tablas conservan la organización, jerarquía y densidad de las referencias. |
| Tipografía | Segoe UI local; títulos de 26, secciones de 15, texto de tablas de 11 y campos de 12 píxeles lógicos. Importes principales de 32 y beneficio de 20. Sin cortes en las etiquetas de referencia. |
| Espaciado y proporciones | Márgenes de página, altura de tarjetas, ancho de botones, columnas, áreas de campos e ilustración ajustados mediante comparación. Guardar, resumen y factura quedan visibles en el viewport revisado. |
| Color | Azul marino para títulos, azul vivo para acciones, fondo azul claro, tarjetas blancas, filas alternas, badges verdes y beneficio sobre menta. Gradientes y sombras suaves en acciones principales. |
| Recursos | Logo existente conservado. SVG originales de Tabler. Fondo, documentos/reloj y monedas como imágenes optimizadas con procedencia registrada. No se ha colocado una captura completa como interfaz. |
| Copy | Títulos, ayudas, nombres de botones, columnas, etiquetas y mensaje vacío reproducidos. Los valores se calculan con los módulos existentes. |
| Estados | Navegación activa en cada página, presupuesto sin guardar, resumen no disponible, factura de fase 2 deshabilitada, catálogo sin filtro y estado vacío de historial. |
| Controles | Campos, desplegables, botones, tabla, cantidad y deslizador son controles Qt reales. Existen nombres accesibles y estilos de foco; el recorrido completo de teclado no se ha repetido en esta iteración. |

## Iteraciones y correcciones

| Hallazgo | Severidad inicial | Corrección | Estado final |
| --- | --- | --- | --- |
| Campos inferiores y cantidad recortados | P1 | Reducir márgenes verticales y ajustar alturas nativas; ventana mínima de 1115 × 628. | Resuelto |
| Texto de navegación del historial incompleto | P2 | Ajustar tamaño de texto, ancho interior y separación del icono. | Resuelto |
| Acciones de cabecera y anchos de columnas desalineados | P2 | Fijar medidas de acciones, distribuir columnas y alinear encabezados/importes. | Resuelto |
| Historial vacío con ilustración pequeña y texto demasiado bajo | P2 | Ajustar ilustración, espaciado y altura del panel según la referencia. | Resuelto |
| Bordes, tonos, iconos y tarjetas del resumen poco fieles | P2 | Cápsula de porcentaje, tiles de iconos, tarjeta menta a todo el ancho, colores y sombras. | Resuelto |
| Recursos estáticos incompletos en capturas repetidas | P2 para la evidencia | Capturas opacas de instancias independientes y máscara redondeada nativa; revisar las comparaciones finales completas. | Resuelto en la evidencia final |

No quedan hallazgos accionables P0, P1 o P2 dentro del alcance de esta revisión visual.

## Diferencias menores e intencionadas

- P3: la ilustración de documentos/reloj y las monedas se han recreado como recursos independientes; algunos detalles de forma y sombra difieren de la imagen original.
- P3: la rasterización de Segoe UI, el acabado de los iconos de Tabler y las curvas del fondo tienen diferencias menores con las imágenes de referencia.
- El deslizador sitúa 10 % en el 20 % de una escala 0–50, de acuerdo con su valor real. La posición del indicador dibujada en la referencia no coincide con ese porcentaje y no se copia.
- Se conserva el logo corporativo optimizado de la entrega anterior, con sus proporciones reales.

## Alcance funcional y siguiente revisión

Se reutilizan calculator.py, catalog.py, models.py, storage.py, documents.py e invoice.py. La captura observa coste 7.495,00 €, beneficio 749,50 € y precio 8.244,50 € al 10 %. Las pruebas automatizadas no se han vuelto a ejecutar; scripts/check_gui.py se ha adaptado a Qt para una verificación posterior solicitada.

Revisión siguiente: abrir run.bat y revisar el diseño con el usuario. La factura continúa pendiente de su plantilla para la fase 2.
