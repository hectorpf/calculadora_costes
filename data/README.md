# Catálogo Excel de demostración

**productos_sinteticos.xlsx** contiene 20 servicios ficticios de encuadernación, acabados, preparación y embalaje. Los precios son inventados.

## Edición

Abre el archivo con Excel u otra aplicación compatible con XLSX. En **Productos**, los encabezados están en la fila 6 y los servicios comienzan en la fila 7. Las celdas amarillas de las columnas E y F son los costes que se pueden ajustar. En **Guía** hay instrucciones y un ejemplo calculado de 4.000 libros.

| Columna | Contenido |
| --- | --- |
| Código | Identificador único del servicio, por ejemplo EN001 |
| Producto | Nombre visible |
| Categoría | Grupo para filtrar en la aplicación |
| Unidad | Libro, cubierta, ejemplar, caja o estuche |
| Coste fijo (€) | Preparación cobrada una vez por servicio y presupuesto |
| Coste unitario (€) | Coste por unidad; admite fracciones de céntimo |
| Activo | Sí o No |
| Notas | Procesos incluidos y aclaraciones |

Conserva la hoja **Productos** y sus ocho encabezados. Para añadir un servicio, usa una fila con todos los datos; el lector también reconoce filas añadidas fuera de la tabla de Excel. Ajusta el rango de la tabla si quieres conservar sus filtros y formato.

Guarda el archivo y pulsa **Actualizar tarifas** en la aplicación. Un Excel inválido no sustituye el catálogo ya cargado. El lector exige códigos únicos, costes no negativos y al menos un servicio activo; admite hasta 5.000 filas y archivos de menos de 10 MB.

## Uso de datos

La cantidad de cada línea corresponde a su unidad. Por ejemplo, 4.000 libros pueden llevar 4.000 cubiertas y un número distinto de cajas. Las notas explican procesos ya incluidos para evitar contabilizarlos dos veces.

Solo este catálogo sintético se versiona. Los otros XLSX/CSV de esta carpeta quedan excluidos de Git. Los datos de clientes y presupuestos se guardan en output/, también excluido.
