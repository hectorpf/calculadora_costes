# BJC Gestión · Presupuestos y clientes

Aplicación de escritorio para Windows x64, versión **0.8.0**. Al abrirla aparece un presupuesto en blanco. La barra lateral permite cambiar de tarea sin perder lo que estás preparando.

**Para empezar**, abre la [guía rápida de dos páginas](docs/Guia-rapida-BJC.pdf) o el [recorrido interactivo con capturas y notas](docs/Recorrido-BJC.html). Ambos funcionan en local y siguen el [presupuesto de prueba de 800 ejemplares](docs/Presupuesto-piloto.pdf). El recorrido permite comparar las pantallas anteriores y probar seis tareas en el puesto de trabajo.

**Antes de trabajar con datos reales**, revisa el Excel de tarifas, los datos de la empresa y las condiciones comerciales. Se incluyen 20 servicios con precios de ejemplo y una serie de facturas DEMO. La conexión con el EBP de la empresa está pendiente de conocer su edición y disponer de una exportación autorizada.

## Descargar desde GitHub

- [BJC Gestión 0.8.0 para Windows (ZIP)](https://github.com/hectorpf/calculadora_costes/releases/download/v0.8.0/BJC-Gestion-0.8.0-Windows.zip)
- [Instalador MSI](https://github.com/hectorpf/calculadora_costes/releases/download/v0.8.0/Instalar-BJC-Gestion-0.8.0.msi)
- [Puente MCP para EBP](https://github.com/hectorpf/calculadora_costes/releases/download/v0.8.0/BJC-EBP-MCP-0.8.0.zip)
- [Versiones anteriores](https://github.com/hectorpf/calculadora_costes/releases)

## Instalar en el ordenador

1. Si recibes el [paquete ZIP para Windows](dist/BJC-Gestion-0.8.0-Windows.zip), pulsa **Extraer todo**. Abre [Instalar-BJC-Gestion-0.8.0.msi](dist/Instalar-BJC-Gestion-0.8.0.msi) con doble clic. Es una compilación local sin firma digital. Comprueba el origen del paquete antes de instalarlo.
2. Mantén la carpeta propuesta. El instalador incluye el programa, Python, los recursos, la plantilla de tarifas y la guía. Crea accesos en el escritorio y en Inicio para el usuario de Windows.
3. Abre **BJC Gestion**. Para practicar sin guardar, pulsa **Probar ejemplo**. Cuando termines, pulsa **Nuevo** y descarta ese ejemplo. Los trabajos de prueba que guardes se quedarán en los datos del usuario.
4. Si vas a trasladar datos de otra instalación, recupera la copia **antes** de crear fichas, tarifas o documentos. Para la migración desde EBP utiliza **Clientes → Importar clientes**.

La oferta se revisa dentro del programa. La guía y otros PDF se abren con el visor predeterminado de Windows. Para editar el precio de los servicios hace falta un programa compatible con archivos Excel. Los datos se guardan en el ordenador y la aplicación funciona sin una conexión permanente.

## Preparar el primer presupuesto

1. En **Cliente**, busca por nombre, NIF o código. Para dar de alta a alguien, pulsa **Nuevo cliente**, escribe el nombre y elige **Guardar y usar**. Si ya has escrito el nombre en la hoja, el botón **Crear ficha** lo lleva a la agenda. También puedes guardar un presupuesto con un nombre suelto.
2. En **Trabajo (opcional)**, escribe una referencia fácil de buscar. En **Buscar servicio**, elige **Rústica fresada**, escribe **800** y pulsa **Añadir** o Intro. Haz clic en el servicio, escribe «mate», elige **Laminado mate de cubierta**, pulsa **Usar 800** y después **Añadir**.
3. Para corregir una línea, selecciónala y usa **Editar cantidad**. Escribe el nuevo total y pulsa **Cambiar cantidad**. **Quitar** elimina la línea. **Sumar** añade unidades a las anteriores. **Deshacer** recupera el último cambio. Si queda una cantidad escrita, añádela o borra el campo para poder guardar.
4. Elige el beneficio **Sobre el coste** o el **Margen sobre venta**. El precio sin IVA aparece en la cabecera azul. Pulsa **Guardar presupuesto** y revisa el identificador que aparece.
5. Pulsa **Ver PDF del cliente**. Verifica los datos en pantalla y utiliza **Guardar como…** para elegir la carpeta de destino. **Costes internos** incluye los costes y el beneficio. Consérvalo en la empresa.
6. En **Guardados** busca por cliente, trabajo, fecha o número. **Hacer copia** mantiene los precios para que puedas modificarlos. Si el Excel difiere, **Revisar tarifas** permite comparar los dos totales y elegir. Al editar un presupuesto guardado aparecerá **Guardar copia**. El original se conserva.

Puedes buscar con **Ctrl + F**, guardar el presupuesto con **Ctrl + S**, comenzar otro con **Ctrl + N** y abrir la guía con **F1**. La aplicación pregunta antes de descartar cambios. Guarda el trabajo antes de apagar el equipo.

## Clientes de EBP

**Clientes → Importar clientes → Elegir la carpeta de EBP…** busca el listado principal **Clientes** y, si están disponibles, los listados **Contactos** y **Direcciones**. Se enlazan por código. Con **Elegir un archivo…** puedes abrir un Excel, un listado delimitado o un lote JSON. El perfil **EBP · Clientes** propone cómo colocar cada dato en la ficha.

Comprueba las columnas y pulsa **Revisar clientes**. Solo se crean altas aptas. Las actualizaciones requieren marcar una casilla. Las incidencias se pueden guardar por número de fila y motivo. Se hace una copia previa y se vuelven a comprobar las coincidencias al confirmar. Los clientes inactivos siguen disponibles para consulta.

Consulta la [guía de importación, ejemplos y puente MCP local](docs/ebp.md). El conector opcional permite revisar recuentos y abrir el mismo asistente desde una carpeta autorizada. El operador confirma en Gestión. Las facturas, los saldos y el histórico de EBP quedan fuera de esta importación de clientes.

## Cambiar las tarifas sin programar

1. En **Tarifas**, pulsa **Crear mi Excel…** y elige una ubicación propia. Si ya tienes un catálogo, pulsa **Elegir otro Excel…**.
2. En la hoja **Productos**, edita las celdas amarillas o añade filas. Conserva las ocho columnas de la plantilla y escribe **Sí** o **No** en Activo. Los códigos tienen que ser únicos.
3. Guarda el Excel y pulsa **Actualizar tarifas**. Si ya elegiste una copia de trabajo, puedes abrirla de nuevo desde **Abrir Excel de tarifas**.
4. Comprueba que las unidades de cada servicio son las correctas y consulta las notas antes de combinar procesos. El coste fijo se cuenta una vez por servicio. El historial conserva las tarifas de cada trabajo.

Si el nombre, la unidad o la disponibilidad de un servicio han cambiado, revisa la línea manualmente. El programa conserva el precio anterior hasta que elijas cómo proceder.

## Fórmulas de la simulación

El coste de cada servicio suma la preparación fija y el coste por unidad multiplicado por la cantidad. Volver a añadir el mismo servicio agrupa las cantidades. El coste del presupuesto es la suma de sus servicios.

- **Sobre el coste** multiplica el coste por el porcentaje dividido por 100 para obtener el beneficio. El precio suma coste y beneficio.
- **Margen sobre venta** divide el coste entre (1 − porcentaje / 100). El beneficio es la diferencia entre el precio y el coste. El margen ha de ser inferior al 100 %.
- El cálculo usa Decimal y redondea a céntimos con HALF_UP. El coste unitario conserva la precisión antes de multiplicar. Los porcentajes que se muestran corresponden a los importes redondeados.

| Ejemplo con tarifas ficticias | Coste | Beneficio del 25 % sobre coste | Precio sin IVA |
| --- | ---: | ---: | ---: |
| 4.000 libros en rústica fresada, EN001 | 7.495,00 € | 1.873,75 € | **9.368,75 €** |
| 800 libros EN001 y 800 cubiertas con laminado AC001 | 1.839,00 € | 459,75 € | **2.298,75 €** |
| 1.200 libros EN001 y 1.200 cubiertas con laminado AC001 | 2.691,00 € | 672,75 € | **3.363,75 €** |

En el primer caso, la preparación son 95 € y el coste unitario es 1,85 €. El 25 % sobre coste equivale al 20 % de margen sobre venta. Se puede escribir un recargo superior al 100 %, por ejemplo un 300 %.

## Facturas y cobros

1. Desde un presupuesto guardado, pulsa **Facturar…**. **Datos y conceptos** abre campos amplios. **Aplicar y revisar** actualiza la vista previa. También puedes seleccionar un campo de la hoja o usar **Campos de la factura → Editar campo**. Intro aplica el cambio, Ctrl + Intro confirma varias líneas y Esc cancela la edición.
2. Una ficha de cliente puede aportar dirección fiscal, NIF, código, forma y plazo de pago. Revisa los datos, la fecha de vencimiento, los anticipos y su fecha. La base inicial coincide con el precio de venta del presupuesto. La preparación recoge el ajuste de redondeo del reparto. El editor permite cambiar cantidades, conceptos y precios sin alterar el presupuesto.
3. **Guardar borrador** permite continuar desde **Facturas y cobros → Borradores**. Si otra ventana cambió el borrador, revisa la versión reciente antes de volver a guardar. Solo los documentos confirmados forman parte del resumen.
4. **Generar y guardar PDF** guarda la vista previa y sus datos. La configuración de prueba usa la serie DEMO, IVA inicial del 21 % y transferencia a 60 días. Los conceptos admiten varios tipos de IVA. Los anticipos se descuentan del total con IVA.
5. En **Facturas y cobros**, el filtro inicial muestra lo pendiente por vencimiento. Busca por empresa, número o NIF. **Registrar cobro** propone el saldo completo. Si el ingreso es parcial, corrige el importe antes de guardar. El historial permite corregir y retirar movimientos con confirmación.
6. **Más opciones → Corregir factura** mantiene número y cobros y archiva otra versión. **Duplicar con número nuevo** crea otra factura. El programa impide dejar el total por debajo de lo ya cobrado. La versión vigente se usa para los totales.

Los borradores no reservan la numeración. La presentación y la lógica de la serie DEMO sirven para ensayar el proceso. Conviene validar la emisión y las correcciones con la empresa antes de utilizar documentación real.

## Gastos y resumen mensual

- En **Gastos y pagos** registra concepto, categoría, base, IVA y fecha. **Ya está pagado** permite indicar la fecha real del pago. **Más detalles y repetición mensual** añade proveedor, periodo y vencimiento. Puedes cambiar o detener una repetición conservando los meses anteriores. Las previsiones se muestran al activar su casilla.
- En **Resumen mensual** elige el mes o el acumulado del año. Puedes abrir el detalle de facturación, cobros y gastos. Los pendientes se calculan a la fecha de corte. Al revisar un mes anterior, los cobros posteriores se presentan por separado en la ficha.
- Facturación, producción, gastos y resultado estimado se muestran sin IVA. Los cobros y saldos pendientes incluyen IVA. El resultado depende del coste conocido de los presupuestos vinculados. Rehacer una factura puede cambiar la lectura de un periodo anterior.

## Guardar y trasladar datos

**Mis datos y copias → Crear copia en otra carpeta…** genera un ZIP comprobado. Guarda una copia en un medio independiente con acceso restringido. El ZIP contiene información de la empresa y no lleva contraseña. No incluye los listados originales de EBP ni sustituye la copia de ese programa.

Para recuperarlo, utiliza una instalación vacía en el destino. Cierra las demás ventanas de Gestión y ve a **Mis datos y copias → Recuperar copia de otro equipo…**. Elige el ZIP, confirma y abre de nuevo Gestión. Compara los recuentos, los importes y el Excel antes de retirar ninguna copia antigua. La recuperación no mezcla perfiles.

| Ubicación | Para qué sirve |
| --- | --- |
| `%LOCALAPPDATA%\Programs\BJC Gestion` | Programa instalado por usuario |
| `%LOCALAPPDATA%\BJC Dovier\Gestion` | Datos de la edición instalada |
| `output/` | Datos al iniciar desde código con `run.bat` |
| `gestion.sqlite3` | Fichas, identificadores del ERP, versión vigente, cobros, gastos y pagos |
| `presupuestos/`, `ofertas/`, `resumenes/` | Cálculos guardados, PDF para el cliente y resúmenes internos |
| `borradores_factura/` y `facturas/` | Borradores, documentos y versiones anteriores |
| `copias/` | Copias locales anteriores a cada importación confirmada |
| `preferencias.json` | Ubicación del catálogo elegido |

## Desarrollo y comprobaciones

Para desarrollar con Python 3.11 o posterior abre una consola en la raíz y ejecuta estos comandos. Para utilizar el instalador no se requiere una consola.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.bat
```

El catálogo de demostración se distribuye en `data/productos_sinteticos.xlsx`. Los recursos están en `assets/`, la paleta en `src/calculadora_costes/theme.py`, el estilo en `src/calculadora_costes/theme.qss` y las plantillas en `templates/`. El emisor y la configuración de prueba están en `config/empresa.json`.

La [validación de la versión 0.8](docs/validacion-0.8.md) recoge el piloto, las pruebas y el empaquetado. Los informes de [interfaz anterior](design-qa.md), [facturación](docs/facturacion.md), [gestión](docs/gestion.md), [versión 0.6](docs/simplificacion.md) y [versión 0.7](docs/validacion-0.7.md) se conservan como antecedentes.
