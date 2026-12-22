---
name: "BJC Gestión"
description: "Presupuestos y gestión de encuadernación en Windows con Qt Widgets."
colors:
  logo: "#294e9b"
  logo-hover: "#1f4087"
  logo-pulsado: "#19346d"
  tinta: "#12244b"
  texto: "#3b4860"
  apoyo: "#4f5b72"
  papel: "#ffffff"
  fondo-oscuro: "#cfdcf6"
  fondo-claro: "#eff4fd"
  seleccion: "#e8effb"
  linea: "#dfe6f3"
  borde: "#8795b0"
  beneficio: "#0b6a4b"
  coste: "#a12b45"
  aviso: "#8a5200"
typography:
  caption:
    fontFamily: "Segoe UI Variable Text"
    fontSize: "14px"
  captionStrong:
    fontFamily: "Segoe UI Variable Text Semibold"
    fontSize: "14px"
  body:
    fontFamily: "Segoe UI Variable Text"
    fontSize: "16px"
  bodyStrong:
    fontFamily: "Segoe UI Variable Text Semibold"
    fontSize: "16px"
  heading:
    fontFamily: "Segoe UI Variable Display Semibold"
    fontSize: "20px"
    letterSpacing: "-0.1px"
  figure:
    fontFamily: "Segoe UI Variable Display Semibold"
    fontSize: "24px"
    letterSpacing: "-0.2px"
  title:
    fontFamily: "Segoe UI Variable Display Semibold"
    fontSize: "28px"
    letterSpacing: "-0.3px"
  total:
    fontFamily: "Segoe UI Variable Display Semibold"
    fontSize: "40px"
    letterSpacing: "-0.8px"
rounded:
  sheet: "20px"
  control: "20px"
  field: "20px"
  option: "14px"
  small: "17px"
  segment: "17px"
spacing:
  campo-etiqueta: "6px"
  grupo: "10px"
  bloque: "20px"
  columnas: "20px"
  margen-panel: "24px"
components:
  primary:
    backgroundColor: "{colors.logo}"
    textColor: "{colors.papel}"
    rounded: "{rounded.control}"
    padding: "0 15px"
  secondary:
    rounded: "{rounded.control}"
    padding: "0 15px"
  small:
    rounded: "{rounded.small}"
    padding: "0 13px"
  segment:
    rounded: "{rounded.segment}"
    padding: "0 14px"
  input:
    typography: "{typography.body}"
    rounded: "{rounded.field}"
    padding: "0 14px"
  nav:
    rounded: "{rounded.control}"
    padding: "0 11px"
  gain:
    backgroundColor: "#e3f4ec"
    rounded: "14px"
  totalValue:
    textColor: "{colors.papel}"
    typography: "{typography.total}"
---

# Design System: BJC Gestión

## Overview

**Creative North Star: «Cristal sobre papel»**

Sigue el estilo Liquid Glass, a petición del usuario, con los azules del logo. Los mandos son de cristal y el contenido va sobre paneles blancos y planos. Detrás, un fondo de ondas claras da al cristal algo que doblar.

El azul del logo es el único color de marca. Cubre la cabecera del precio y las acciones principales.

El contorno ondulado del sello es la firma visual. Numera los tres pasos del presupuesto, acoge los iconos de las tablas vacías y se estampa en la cabecera del precio al guardar.

**Rasgos principales**

- Tres pasos numerados. Cada sello se rellena y muestra una marca al completarse.
- Una pastilla blanca señala la sección activa. Al cambiar, viaja como una lente de cristal que aumenta los rótulos que cruza.
- El total sin IVA, en blanco sobre azul, domina la lectura del presupuesto.
- Cristal en botones secundarios, navegación, selectores y desplegables. Nunca en tablas, formularios, paneles ni avisos, y nunca un cristal sobre otro.

## Colors

La paleta completa está en `src/calculadora_costes/theme.py`. `theme.qss` y los controles dibujados con `QPainter` usan esos mismos nombres. Un nombre que no exista detiene el arranque.

La escala azul parte del `#294E9B` del sello y conserva su tono (OKLCH, 263°). El verde identifica el beneficio y los cobros. El granate distingue los costes, los gastos y lo pendiente. El ámbar queda para los avisos y los cobros parciales. Cada estado lleva su texto.

Todos los textos superan 4,5:1 sobre su fondo, también sobre el punto más oscuro de las ondas (`canvas`). Las dos series del gráfico, `#294E9B` y `#C2566E`, se distinguen con las formas habituales de daltonismo.

## Typography

Segoe UI Variable, la letra de Windows 11, con Segoe UI como alternativa en Windows 10. Seis tamaños y dos pesos, definidos en `TYPE` (`theme.py`). `theme.qss` los usa por su nombre, como `@title@`, y lo dibujado a mano, con `typeface("title")`.

| Nivel | Tamaño | Uso |
| --- | ---: | --- |
| `caption` | 14 px | Descripciones, etiquetas y encabezados de tabla |
| `body` | 16 px | Campos, tablas, navegación y botones |
| `heading` | 20 px | Pasos, paneles y cifras de lista |
| `figure` | 24 px | Indicadores y títulos de diálogo |
| `title` | 28 px | Título de la página |
| `total` | 40 px | Precio de venta (32 px en ventanas bajas) |

El peso normal es para leer y la seminegrita para títulos, etiquetas, acciones e importes clave. Se pide por el nombre de su familia: Qt no interpola los pesos de esta letra y un 600 acababa en negrita. Desde 20 px se usa el corte Display, algo más cerrado. Las cifras de las tablas miden todas lo mismo de ancho para que los importes cuadren en columna. Los importes largos reducen la letra antes que cortarse, también en las tablas.

## Layout

Las medidas son píxeles lógicos de Qt. La barra lateral permanece fija al desplazar el contenido. El tamaño de referencia es 1244 × 618, el de una pantalla de 1920 × 1080 con escala del 150 %.

| Ancho de ventana | Barra lateral | Panel de precio |
| --- | ---: | ---: |
| 1120 px o más | 220 px | 318 px |
| De 980 a 1119 px | 188 px | 291 px |
| Menos de 980 px | 188 px | 275 px |

El aire separa lo que no va junto. Entre una etiqueta y su campo hay 6 px, dentro de un bloque unos 10 y entre bloques al menos el doble. El margen de los paneles es de 20 a 24 px. En ventanas altas el espacio de más se reparte también entre los bloques, no solo en la tabla. En las bajas se reduce por pasos (`_fit_budget`): 820, 690, 605, 535 y 445 px de alto.

La barra lateral separa sus tres grupos con líneas finas. A partir de 720 px de alto las sustituyen los títulos Trabajo, Administración y Precios.

Por debajo de 1120 px, el panel repite el cliente y el trabajo. La tabla de servicios oculta «Fijo» por debajo de 1190 px y «Coste/ud.» por debajo de 1080 px. Por debajo de 1010 px, `tighten` estrecha títulos, botones y desplegables, y se ocultan la categoría en Tarifas y el número en Guardados.

Las filas de las tablas miden 44 px, y 40 px las del presupuesto. Con menos de 605 px de alto desaparecen los porcentajes rápidos. Con menos de 540 px, las líneas de la barra lateral. Con menos de 535 px se recoge el desglose de costes y las filas del presupuesto bajan a 31 px.

En el resumen, los cuatro indicadores pasan a dos por fila cuando la página mide menos de 800 px.

## Elevation & Depth

Tres planos: ondas al fondo, paneles blancos al 84 % con una sombra azulada suave y mandos de cristal encima. En los diálogos los paneles son blancos con una línea.

`glass.py` dibuja el cristal con el shader de `assets/glass` en un único contexto de OpenGL. Cada pieza se guarda como imagen y solo se rehace al interactuar, así que en reposo no consume. Si el equipo no tiene OpenGL 3.3, los botones quedan como cápsulas planas y la marca de selección cambia al instante. En alto contraste el fondo es blanco, no hay cristal y las líneas y los textos se oscurecen.

En Windows 11 la barra de título toma el tono claro del fondo.

## Shapes

Paneles, barra lateral y desplegables, 20 px. Campos, botones, buscadores y selectores son cápsulas. La opción señalada mide 14 px, para seguir la curva de su hoja. Los estados de las tablas son etiquetas con extremos redondos. El sello tiene diez ondas con una amplitud del 4,5 % del radio, medidas sobre el logo (`seal_path`).

## Components

- **Navegación.** Tres grupos: Trabajo, Administración y Precios. La lente (`Track`) llega en unos 0,3 s y se posa sin rebotes visibles. En alto contraste o con las animaciones de Windows desactivadas, cambia al instante.
- **Cabecera de página.** Título y acciones en la misma línea, con la descripción debajo a todo el ancho (`page_header`).
- **Acciones.** El botón principal es una cápsula azul con degradado. Los secundarios son de cristal claro: se hinchan un poco bajo el puntero y crecen al pulsarlos. Hay un solo botón principal en cada zona.
- **Campos y selectores.** Lo que se escribe va en blanco con borde. Lo que solo se elige (`Select`) es de cristal, como un botón, con el texto azul. El foco dibuja un borde azul de 2 px. Los botones y las tablas muestran el foco al llegar con el teclado.
- **Desplegables.** Listas, resultados de búsqueda, menús y calendario salen de su control como una hoja de cristal esmerilado (`popups.py`). La hoja crece en unas dos décimas de segundo, la flecha gira y una cápsula se desliza hasta la opción señalada. Se abre hacia abajo en cuanto caben cinco filas, hacia arriba si no, y nunca fuera de la pantalla. Una marca señala la opción elegida, los datos secundarios van a la derecha y lo que coincide con la búsqueda queda en negrita. El esmerilado mantiene 4,5:1 sobre el fondo más oscuro. Sin OpenGL o con contraste alto, la hoja es blanca.
- **Calendario.** El sello del logo marca el día elegido y un punto señala hoy. El título abre los meses para saltar de año. Flechas, Re Pág, Av Pág, Intro y Escape funcionan como en cualquier calendario de Windows.
- **Opciones excluyentes.** Los porcentajes rápidos, los filtros de cobro y la escala del PDF comparten el control segmentado (`segments`).
- **Búsqueda y cifras.** Un clic sobre una opción elegida permite buscar otra. Las búsquedas sin terminar admiten correcciones. Al entrar en Cantidad o Beneficio, el primer clic selecciona el valor y el segundo permite colocar el cursor.
- **Editar cantidad.** El valor anterior se lee por separado. El campo empieza vacío y el texto inferior anticipa el resultado. «Cambiar cantidad» se activa al escribir una cifra válida y distinta.
- **Tabla.** Filas con separador fino, selección de fila completa y texto íntegro al detener el puntero. Vacía, muestra el sello con el icono de la sección, qué falta y cómo seguir.
- **Precio y oferta.** «Guardar presupuesto» da paso a «Ver PDF del cliente» en el mismo sitio y el sello blanco se estampa en la cabecera en 260 ms. «Costes internos» se consulta aparte.
- **Resumen mensual.** Cuatro indicadores con su IVA y su acceso al detalle. Debajo, el gráfico anual y el desglose del resultado estimado. Al señalar un mes se leen sus importes, que también están en la tabla «Evolución».

## Do's and Don'ts

### Do:

- **Sí.** Alinear a la derecha los importes y sus encabezados en las tablas.
- **Sí.** Acompañar cada estado con texto y conservar el foco de teclado visible.
- **Sí.** Usar `Select`, `DateField` y `Button.setMenu` en las pantallas nuevas, nunca los desplegables de Qt sin vestir.
- **Sí.** Tomar los colores y la letra de `theme.py`, nunca escribirlos en una pantalla.

### Don't:

- **Evitar.** Incluir el coste o el beneficio en el PDF para el cliente.
- **Evitar.** Ocultar el total para dejar sitio al desglose o a los porcentajes rápidos.
- **Evitar.** Añadir otro color de marca o poner cristal detrás de datos y textos largos.
