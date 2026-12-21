---
name: "BJC Gestión"
description: "Presupuestos y gestión de encuadernación en Windows con Qt Widgets."
colors:
  texto: "#172941"
  papel: "#ffffff"
  venta: "#0756b5"
  accion: "#0662d1"
  foco: "#0868d9"
  foco-boton: "#123f7a"
  seleccion: "#d8eaff"
  beneficio: "#065841"
  coste: "#84243b"
  aviso: "#9a3248"
typography:
  pageTitle:
    fontFamily: "Segoe UI"
    fontSize: "29px"
    fontWeight: 700
  section:
    fontFamily: "Segoe UI"
    fontSize: "19px"
    fontWeight: 650
  field:
    fontFamily: "Segoe UI"
    fontSize: "15px"
    fontWeight: 600
  body:
    fontFamily: "Segoe UI"
    fontSize: "15px"
  input:
    fontFamily: "Segoe UI"
    fontSize: "16px"
  muted:
    fontFamily: "Segoe UI"
    fontSize: "14px"
  profitValue:
    fontFamily: "Segoe UI"
    fontSize: "20px"
    fontWeight: 700
  totalValue:
    fontFamily: "Segoe UI"
    fontSize: "36px"
    fontWeight: 700
rounded:
  sheet: "23px"
  lens: "20px"
  primary: "20px"
  secondary: "19px"
  small: "16px"
  preset: "15px"
  profit: "13px"
  input: "11px"
spacing:
  campo-etiqueta: "3px"
  grupo: "8px"
  columnas: "14px"
  margen-horizontal: "16px"
components:
  primary:
    textColor: "{colors.papel}"
    rounded: "{rounded.primary}"
    padding: "0 14px"
  secondary:
    rounded: "{rounded.secondary}"
    padding: "0 14px"
  small:
    rounded: "{rounded.small}"
    padding: "0 10px"
  preset:
    rounded: "{rounded.preset}"
    padding: "0 4px"
  filter:
    rounded: "{rounded.secondary}"
    padding: "0 14px"
  input:
    typography: "{typography.input}"
    rounded: "{rounded.input}"
    padding: "0 11px"
  nav:
    rounded: "{rounded.lens}"
    padding: "0 9px"
  profit:
    backgroundColor: "#e2f6ee"
    rounded: "{rounded.profit}"
  totalValue:
    textColor: "{colors.venta}"
    typography: "{typography.totalValue}"
---

# Design System: BJC Gestión

## Overview

**Creative North Star: «Cristal sobre luz azul»**

BJC Dovier organiza el presupuesto en una hoja clara entre dos paneles de cristal. La barra izquierda indica dónde estás. El panel derecho mantiene juntos el precio de venta, el estado del trabajo y la siguiente acción.

La referencia es Liquid Glass de Apple. Qt pinta la luz, los reflejos y la refracción dentro de la ventana de Windows. La hoja central, más opaca, facilita comparar servicios y leer las cifras.

**Rasgos principales**

- Tres pasos numerados para cliente, servicios y precio.
- Una lente blanca señala la sección activa.
- El total sin IVA domina la lectura del presupuesto.

## Colors

La tinta azul une los títulos, los controles y las tablas. El azul intenso destaca el precio y las acciones principales. El verde identifica el beneficio y los cobros. El granate distingue los costes y los avisos, siempre con su etiqueta o explicación.

## Typography

Segoe UI mantiene la lectura habitual de Windows. El título identifica la página, los encabezados separan los pasos y cada campo conserva su etiqueta encima. El total parte de 36 px, o de 30 px en ventanas bajas. Si la cifra es larga, Qt reduce el cuerpo de dos en dos hasta un mínimo de 16 px.

## Layout

Las medidas son píxeles lógicos de Qt. La barra lateral permanece fija al desplazar el contenido. La hoja de trabajo ocupa el espacio entre la barra y el precio.

| Ancho de ventana | Barra lateral | Panel de precio |
| --- | ---: | ---: |
| 1120 px o más | 210 px | 318 px |
| De 980 a 1119 px | 184 px | 291 px |
| Menos de 980 px | 184 px | 275 px |

Por debajo de 1120 px, el panel repite el cliente y el trabajo. La tabla oculta «Fijo» por debajo de 1190 px y «Coste/ud.» por debajo de 1080 px. Con menos de 605 px de alto desaparecen los porcentajes rápidos. Con menos de 535 px se recoge el desglose de costes y las filas pasan de 39 a 31 px.

## Elevation & Depth

`Surface` dibuja el fondo azul, aguamarina y violeta. `GlassPanel` toma dos muestras ampliadas para el bisel y una difusa para el interior. El reflejo sigue al puntero. La sombra se pinta en el fondo, detrás del panel. En alto contraste el fondo es liso y los paneles son blancos con contorno oscuro.

## Shapes

La hoja y los paneles comparten esquinas de 23 px. Los bordes interiores del cristal siguen la misma curva. Los botones tienen extremos redondeados, los campos y las tablas mantienen esquinas de 11 px y cada número de paso ocupa un círculo de 26 px.

## Components

- **Navegación.** Iconos SVG de Tabler y texto a la izquierda. La lente se desplaza en 190 ms con desaceleración `OutCubic`. En alto contraste o con el efecto de Qt desactivado, la selección cambia al instante.
- **Acciones.** El botón principal combina degradado azul, texto blanco y sombra suave. Los secundarios aclaran el fondo al pasar el puntero. La pulsación oscurece el azul principal y los controles inactivos se atenúan.
- **Campos y filtros.** El foco dibuja un borde de 2 px, azul en los campos y azul oscuro en los botones. Los filtros y porcentajes seleccionados cambian el relleno, el borde y el peso del texto.
- **Búsqueda y cifras.** Un clic sobre una opción elegida permite buscar otra. Las búsquedas sin terminar admiten correcciones. Al entrar en Cantidad o Beneficio, el primer clic selecciona el valor y el segundo permite colocar el cursor.
- **Editar cantidad.** El valor anterior se lee por separado. El campo empieza vacío y el texto inferior anticipa el resultado. «Cambiar cantidad» se activa al escribir una cifra válida y distinta.
- **Tabla.** Filas alternas, selección de fila completa y texto íntegro al detener el puntero. En Servicios, Intro o doble clic permite editar la cantidad.
- **Precio y oferta.** «Guardar presupuesto» da paso a «Ver PDF del cliente» en el mismo sitio. La vista del PDF muestra el total sin IVA y permite guardar una copia. «Costes internos» se consulta aparte.
- **Resumen mensual.** Los tres indicadores superiores aclaran si incluyen IVA y ofrecen acceso al detalle. El verde y el rosa agrupan cobros, gastos y saldos.

## Do's and Don'ts

### Do:

- **Sí.** Alinear a la derecha los importes y sus encabezados en las tablas.
- **Sí.** Acompañar cada estado con texto y conservar el foco de teclado visible.

### Don't:

- **Evitar.** Incluir el coste o el beneficio en el PDF para el cliente.
- **Evitar.** Ocultar el total para dejar sitio al desglose o a los porcentajes rápidos.
