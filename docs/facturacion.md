# Facturación — versión 0.5.0

**Fecha:** 30/09/2026. **Alcance:** editor y PDF, clientes, versiones y seguimiento de cobros integrados en la aplicación local Windows; serie DEMO confirmada por el usuario.

## Gestión añadida en 0.5.0

La pestaña **Facturas** reúne el archivo con filtros por cliente/mes/estado, búsqueda y totales. **Editar / rehacer** guarda otra versión del mismo número y conserva PDF anteriores/cobros. **Versiones** abre documentos previos y **Duplicar** propone otro número sin trasladar anticipos ni cobros. Solo la vigente cuenta en los totales. Las revisiones tienen su propio borrador, recuperable en Facturas → Borradores.

El desplegable del editor toma empresas de **Empresas cliente**, copia datos fiscales/dirección/código y calcula vencimiento desde emisión según plazo 60/90/120 o personalizado. **Guardar / editar ficha** permite reutilizar lo escrito en la hoja. El editor se abre en Página y mantiene Guardar borrador y Generar/Guardar versión visibles, con la ficha desplazable.

**Cobros / pagada** registra movimientos con fecha e importe y permite corregirlos. Un nuevo anticipo necesita fecha confirmada; los importados sin fecha se identifican y no inventan ingresos mensuales. Se preservan sus correcciones al rehacer. Detalles en [gestion.md](gestion.md).

## Revisión del modelo

Se inspeccionó visualmente la única página de Factura A_FA260184.pdf y sus posiciones, fuentes, imagen y trazos. Se preparó una base sin datos del cliente anterior ni importes y se reconstruyó una factura con los datos del modelo para comparar formato, columnas, cabecera y pie. La estructura gráfica procede del original; los textos variables se componen con las fuentes de Windows. Puede haber pequeñas diferencias de rasterización o métricas entre versiones de esas fuentes.

El modelo presenta base 871,80 €, IVA 21 % de 183,08 € y total 1.054,88 €. La aplicación conserva sus posiciones y calcula esos campos a partir de los conceptos editados.

## Artefactos de la primera integración del editor (0.4.0)

- [Editor](preview_factura.png): hoja editable y controles Qt en modo Página. Las guías permiten localizar los campos.
- [Historial](preview_facturas_guardadas.png): documento final recuperado con acceso a PDF, carpeta y copia editable.
- [PDF DEMO](factura_demo.pdf) y [vista renderizada](factura_demo.png): EN001 × 4.000 al 10 % de beneficio, cliente ficticio y concepto editado a «Rústica fresada · catálogo de otoño».
- Base de venta: 8.244,50 €; IVA 21 %: 1.731,35 €; total: **9.975,85 €**.
- Se guardó y recuperó el borrador; después se guardó el PDF desde el editor y se leyeron sus datos finales. El concepto editado se conserva y PDF/JSON coinciden con sus huellas de contenido.
- Un documento de 17 conceptos largos se distribuyó en **tres páginas**, todas renderizadas e inspeccionadas. Cuatro tipos de IVA (0, 4, 10 y 21 %), base 15.950,08 €, IVA 1.313,54 €, anticipo 100 € y total **17.163,62 €**. Se revisaron saltos, ajuste de conceptos, cuadro fiscal y totales en la última hoja. Artefactos en work/invoice-reference/.

Los ejemplos de revisión usan una carpeta de trabajo. No se añaden muestras de revisión al historial de uso del usuario.

## Conservación de datos

- El borrador guarda la edición vinculada al presupuesto, sin PDF emitido.
- Una factura final se publica con PDF y JSON juntos, sin reemplazar un número existente.
- El PDF utiliza los bytes de la vista previa, tras aplicar el campo activo. La huella de los datos impide confirmar una vista previa anterior.
- El historial comprueba PDF/JSON y conserva archivos dañados con un aviso.
- Crear copia editable propone otro número y conserva la factura previa. Editar la factura no altera el presupuesto.

## Recorrido para revisión del usuario

1. Abre run.bat, carga el ejemplo y guarda el presupuesto.
2. Pulsa Generar factura; completa dirección y CIF/NIF sobre la hoja.
3. Cambia un concepto, precio o IVA; aplica con Intro o Ctrl+Intro y revisa el total.
4. Guarda borrador, cierra y vuelve a abrir Generar factura para recuperar la edición.
5. Genera y guarda PDF; consúltalo en la pestaña Facturas y registra un cobro parcial con su fecha.
6. Usa Editar / rehacer para conservar el número y crear una versión; comprueba el PDF anterior en Versiones. Duplicar crea otra factura con número nuevo.

La plantilla admite hasta 250 conceptos/notas, 30 páginas y cuatro tipos de IVA. Los textos que no caben en campos fijos se rechazan con un mensaje, sin recortarlos ni guardar un PDF incompleto. Cantidades: dos decimales; precio unitario: cuatro; IVA y anticipos: dos. Se rechazan negativos y anticipos superiores al total.

## Alcance de la revisión

La integración inicial 0.4.0 se revisó con artefactos Qt/PDF. En 0.5.0 se han ejecutado 37 pruebas y 15 recorridos Qt; incluyen desplegable, plazos, borrador, edición sobre hoja, PDF confirmado, nueva versión, documentos anteriores y conservación de cobros. Se ha renderizado e inspeccionado el PDF v2 generado desde el editor. Captura actual en gestion/editor.png; evidencia y auditoría en gestion.md.

La aceptación con datos reales y el instalador siguen en las fases siguientes.
