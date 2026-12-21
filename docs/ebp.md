# Traer clientes de EBP a BJC Gestión

La ruta más corta es **Clientes → Importar clientes → Elegir la carpeta de EBP…**. Permite revisar datos antes de guardar nada. Si solo tienes un fichero, usa **Elegir un archivo…**.

Se ha preparado y probado el importador con datos ficticios. Falta identificar la edición, versión y formato del EBP de la empresa. Se necesitan una copia de seguridad legible y una exportación de muestra para confirmar los campos. La aplicación no abre el archivo de trabajo original de EBP ni escribe en él.

## Qué conviene recuperar

La ficha española de Gestión Comercial PRO describe exportación de clientes y direcciones en CSV y distingue las direcciones de facturación y entrega. También contempla clientes potenciales y bloqueados. Es una referencia para orientar el trabajo. Las funciones disponibles pueden variar en la instalación que se conserve. [Ficha de EBP España, página 2](https://es.ebp.com/wp-content/uploads/2021/12/EBP_GESCOM_PRO_compressed.pdf#page=2)

1. Conserva el equipo y los ficheros del programa antiguo. Con acceso autorizado, identifica el producto, la versión, la empresa y el ejercicio abierto. Haz una copia independiente y conserva una copia sin modificar. El asistente de exportación documentado para otras ediciones recomienda hacer primero una copia y permite generar archivos delimitados. [Ayuda oficial de EBP sobre exportación](https://support.ebp.com/hc/fr/articles/360009210877-R%C3%A9aliser-un-export-de-donn%C3%A9es-dans-EBP-Gestion-Commerciale)
2. Busca la exportación de **Clientes** con títulos de columnas. Solicita el código original como texto, identificador estable si existe, nombre fiscal, NIF, domicilio de facturación, código postal, población, provincia, país, teléfonos, correo, días, forma de pago, estado y tipo de tercero. Comprueba si hay filtros que oculten clientes inactivos.
3. Si los contactos y las direcciones aparecen en listas independientes, exporta cada una con su **código de cliente**. Una empresa puede tener varias personas y sedes. Conserva los archivos tal como salieron y prepara una copia de trabajo en otra carpeta.
4. Si solo queda un respaldo propietario, averigua su versión antes de intentar abrirlo. Trabaja sobre una copia en un entorno compatible. El asistente de Gestión necesita datos tabulares legibles. Una extensión desconocida no se convierte en CSV cambiando su nombre.

Los listados iniciales deben limitarse a lo necesario. Mantén las exportaciones y las copias con acceso restringido. No incluyas contraseñas ni datos bancarios en los ejemplos.

## Primer ensayo sin datos reales

La [carpeta de ejemplo](ejemplo-ebp/) contiene [Clientes.csv](ejemplo-ebp/Clientes.csv), [Contactos.csv](ejemplo-ebp/Contactos.csv) y [Direcciones.csv](ejemplo-ebp/Direcciones.csv). El [lote JSON equivalente](ejemplo_clientes_erp.json) sirve para comprobar el mismo recorrido desde otra herramienta. Son ejemplos del formato que acepta Gestión y no certifican los encabezados de una versión concreta de EBP.

- En una instalación de ensayo vacía, abre **Clientes → Importar clientes → Elegir la carpeta de EBP…** y selecciona la carpeta de los tres CSV. Con un archivo individual puedes seleccionar el perfil **EBP · Clientes** y añadir los anexos con los botones del primer paso.
- Verifica que el código aparece como **00017** y el código postal como **08001**. Revisa la columna **Guardar en**. Puedes elegir otro destino, **Guardar como dato adicional** o **No importar**. Las columnas adicionales se conservan en **Datos del ERP**. Los ficheros auxiliares conservan todos sus campos no vacíos salvo el código usado para enlazarlos.
- Pulsa **Revisar clientes**. En una agenda vacía verás dos altas, una inactiva. Hasta pulsar **Importar 2 clientes** puedes cancelar sin incorporar fichas. Para hacer una demostración en una agenda real, detente en la revisión y cancela.
- Solo en la instalación de ensayo, confirma. Busca **graficas** y abre la ficha **00017**. En **Contactos y direcciones** deben aparecer dos personas y una dirección de entrega. La dirección principal conserva la calle fiscal. La ficha **00018** sigue inactiva. El mismo lote leído otra vez debe dar dos filas **Sin cambios**.

En el recorrido visual se añaden además una ficha ya existente y otra con plazo incorrecto para enseñar los avisos. De ahí que en esas capturas se vean cuatro filas.

## Preparar el lote real

Haz primero una prueba de pocos registros que incluya acentos, ceros a la izquierda, una empresa con varias personas de contacto, una ficha bloqueada, un plazo personalizado y un domicilio de entrega distinto. Coteja la información en ambos programas. Incluye los anexos solo de los clientes del lote.

| Entrada | Qué admite Gestión |
| --- | --- |
| Listado principal | `Clientes.csv`, `Clientes.txt`, `Clientes.tsv`, `Clientes.xlsx` o `Clientes.json`. Un único archivo de ese nombre en modo carpeta. Al elegir un archivo individual, el nombre es libre. |
| Anexos opcionales | `Contactos` y `Direcciones` con extensión CSV, TXT, TSV o XLSX. Cada fila necesita un único campo `CustomerId`, `ThirdId` o equivalente a «Código de cliente». Se vincula por ese código y nunca por un nombre parecido. |
| CSV y texto | Separador de punto y coma, coma, tabulador o barra vertical. Admite UTF-8, UTF-16 con marca inicial y Windows-1252. La primera fila útil debe tener títulos únicos. |
| Excel | Formato XLSX. Se puede escoger la hoja principal visible. En anexos, deja el listado en la primera hoja visible. Pega valores en una copia si hay fórmulas. Guarda códigos largos o con ceros como texto. El formato simple `00000` se respeta en celdas numéricas. |
| JSON | UTF-8, `version` numérica 1, `origen` igual a `EBP` y lista `clientes`. Puede incluir `contactos` y `direcciones`. Una ficha por objeto y valores simples. Los nombres con punto indican campos aplanados. Evita repetir el mismo anexo en el JSON y en un fichero separado. |
| Tamaño | Hasta 32 MiB por archivo, 50.000 filas de datos y 120 columnas por listado. Hasta 4.000 caracteres por celda. El Excel descomprimido tiene un límite de 180 MiB. Si divides una exportación, separa los anexos con los mismos códigos. |

En las fichas, el nombre admite hasta 160 caracteres, el NIF y el código hasta 35, la dirección hasta 600, el correo hasta 160, el teléfono hasta 40 y el identificador de origen hasta 120. Los plazos se expresan en días enteros entre 0 y 730. Si faltan condiciones de pago en un alta, se proponen 60 días y transferencia. Confirma los vencimientos y cualquier regla de fin de mes antes de facturar.

### Cómo se interpretan los campos de EBP

El perfil usa equivalencias sugeridas a partir de las propiedades documentadas de EBP. La persona puede corregirlas durante la revisión. Para la dirección principal se priorizan los campos explícitos de facturación frente a una dirección genérica. [Propiedades de cliente](https://api-aide.ebp.com/html/cd5e5e6c-e33a-ce36-7112-645a81388b1a.htm) · [Dirección](https://api-aide.ebp.com/html/a1050d2b-0444-a72f-9205-d9d12086e488.htm) · [Contacto](https://api-aide.ebp.com/html/dcdf6008-b791-cb5d-33a5-d74c34899033.htm)

| Campo de ejemplo | Tratamiento en Gestión |
| --- | --- |
| `Id` / `UniqueId` | Código visible del cliente e identificador del ERP, conservados por separado. |
| `Name` / `NIF` | Nombre de la ficha y documento fiscal. Para cotejar el NIF se omiten los separadores habituales. El texto original se conserva. |
| `MainInvoicingAddress.Address1` a `Address4` | Líneas de dirección fiscal, seguidas de código postal, ciudad, provincia y país cuando aparecen. |
| `MainInvoicingContact.Email` y `MainInvoicingContact.Phone` | Contacto principal. Los anexos de personas y sedes quedan en una pestaña aparte, consultables y copiables. |
| `ActiveState` | El 0 técnico se interpreta como activo. Los valores 1 a 4 quedan inactivos por precaución en Gestión. Se conserva el estado de origen. [Valores oficiales](https://api-aide.ebp.com/html/2f97b2cf-717a-2104-33ce-b9c34dd27f2e.htm) |
| `ThirdType` | El 1 técnico identifica al cliente. Los prospectos, proveedores y tipos desconocidos se separan para revisión. [Tipos de tercero de EBP](https://api-aide.ebp.com/html/9148339c-830f-64b0-a4d1-596d1a2bb184.htm) |

**Comprueba el sentido de cada columna.** En una columna genérica `Activo`, 0 significa «no». En `ActiveState` significa «activo». Un número ambiguo en `Estado` requiere revisión. Cuando una columna de estado, tipo, bloqueo o eliminación de EBP está asignada y una celda queda vacía, se aparta la fila. Si no se exporta ninguna columna de estado, los clientes nuevos quedan activos. Las bajas por eliminación requieren revisión.

### Confirmar y conciliar

1. Verifica los totales **Nuevos**, **Con cambios**, **Sin cambios** y **Revisar**. Las altas inactivas forman parte de los nuevos. El detalle de la fila muestra los cambios. **Actualizar también las fichas que coinciden** empieza desmarcado y se aplica a todos los cambios aptos, incluso los que estén fuera del filtro visible.
2. **Guardar incidencias…** genera un TXT con filas y motivos. Resuelve códigos repetidos, datos incompatibles, nombres sin identificador común, anexos sin cliente y plazos ambiguos en una copia. Las filas **Revisar** no se guardan. Un anexo cuyo código no se puede asociar bloquea la revisión completa hasta corregirlo o quitarlo.
3. Al confirmar, Gestión vuelve a comparar los registros, crea un ZIP anterior a la importación y escribe el lote en una transacción. Si falla la copia o cambia una coincidencia relevante, se cancela el guardado. Las celdas vacías conservan los valores existentes. La dirección fiscal compuesta se trata como un bloque. Revisa cualquier cambio de domicilio.
4. La importación no borra fichas ni anexos ausentes. Un cambio de orden no genera modificaciones. Si el mismo cliente trae un anexo no vacío con menos filas, queda para revisar. Los datos adicionales se unen por título. Con encabezados distintos pueden quedar campos separados.
5. Contrasta los recuentos en EBP, el informe de incidencias y Gestión. Abre varias fichas, prueba un presupuesto y revisa una factura de prueba sin emitir. Guarda otra copia en un medio independiente. Conserva el histórico de EBP para consultas.

El alcance son las fichas de clientes, sus campos adicionales y los listados de direcciones y contactos vinculables. Las condiciones complejas, contratos, documentos adjuntos, saldos, facturas, cobros y movimientos históricos necesitan identificación y validación propias.

## Puente MCP local opcional para el técnico

La importación funciona con el instalador sin configurar un asistente. Para iniciar la revisión desde un cliente MCP, [scripts/mcp_ebp.py](../scripts/mcp_ebp.py) implementa un servidor local por entrada y salida estándar. Lee archivos preparados en una carpeta fijada por el operador. Aún no se conecta a la base propietaria.

Con Python 3.11 o posterior, en una copia del proyecto se puede crear un entorno separado. El entorno de referencia utiliza Python 3.14 y MCP 2.3.0.

```powershell
py -3 -m venv .venv-ebp
.\.venv-ebp\Scripts\python.exe -m pip install "mcp>=2.3,<3" "openpyxl>=3.1.5,<4" "defusedxml>=0.7.1,<1"
```

Ejemplo de parámetros para un cliente MCP compatible con `stdio`. Adapta las rutas absolutas y el contenedor de configuración de tu cliente. Usa una carpeta controlada que contenga una sola exportación. Si eliges otra ubicación al instalar Gestión, define `BJC_GESTION_EXE` con la ruta completa de `BJC Gestion.exe`.

```json
{
  "command": "C:\\BJC\\proyecto\\.venv-ebp\\Scripts\\python.exe",
  "args": ["C:\\BJC\\proyecto\\scripts\\mcp_ebp.py"],
  "env": {
    "BJC_EBP_CARPETA": "C:\\BJC\\Exportacion",
    "PYTHONUTF8": "1"
  }
}
```

- `comprobar_exportacion_ebp` devuelve recuentos del lote frente a una agenda vacía. La comparación con la agenda real se hace en Gestión.
- `abrir_revision_ebp` solicita la apertura de `BJC Gestion.exe --revisar-clientes <carpeta>`. Se abre otra ventana si la aplicación ya estaba en marcha. El método no confirma altas, no envía fichas al asistente y no sustituye la comprobación visual.

Cuando esté disponible el EBP original, verifica si ofrece una exportación repetible, un acceso de lectura documentado o un formato respaldado por la edición instalada. El adaptador de origen podrá producir el lote de ejemplo conservando identificadores, estados y relaciones. Así se reutilizan el cotejo, la revisión, la copia y el guardado ya probados.
