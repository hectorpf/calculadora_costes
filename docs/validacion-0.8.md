# BJC Gestión 0.8.0 · Piloto de presupuesto

20 de diciembre de 2026 · Windows x64 · Ensayo con un cliente, un encargo y unas tarifas de prueba

[Recorrido con 32 capturas y notas](Recorrido-BJC.html) · [Guía de dos páginas](Guia-rapida-BJC.pdf) · [PDF que recibe el cliente](Presupuesto-piloto.pdf) · [Paquete para Windows](../dist/BJC-Gestion-0.8.0-Windows.zip)

**22 de diciembre.** El recorrido y la guía muestran ya el diseño actual, con la paleta del logo y mandos de cristal. Este informe describe la interfaz tal como se probó el día 20.

## El encargo y el resultado

Editorial Brisa de Papel (prueba) pide encuadernar 800 ejemplares del «Catálogo de otoño» y laminar en mate sus cubiertas. La oferta **P-20261220-361E047A** asciende a **2.298,75 € sin IVA**. El PDF de una página muestra el nombre, el trabajo, los dos servicios, sus cantidades y el total. Advierte que las tarifas son de prueba. Se conserva la identidad de BJC como emisor. No se envió el documento.

| Comprobación interna | Operación | Resultado |
| --- | --- | ---: |
| Rústica fresada | 95,00 € de preparación + 800 × 1,85 € | 1.575,00 € |
| Laminado mate de cubierta | 40,00 € de preparación + 800 × 0,28 € | 264,00 € |
| Coste total | Una preparación por servicio | 1.839,00 € |
| Beneficio | 25 % sobre el coste, equivalente al 20 % del precio de venta | 459,75 € |
| Precio de venta | Coste + beneficio | **2.298,75 €** |

**Piloto por control remoto.** Con el ratón y el teclado, en una carpeta aislada de la versión 0.7, di de alta al cliente, escribí 80 por error y corregí la cantidad a 800. Añadí el laminado, guardé, abrí la oferta en el visor y volví a Gestión. La búsqueda «catalogo de otono» encontró el trabajo. Al abrirlo conservaba número, servicios y precio.

**Repetición en la versión 0.8.** Windows se bloqueó antes de la segunda pasada manual. Repetí el recorrido mediante eventos de ratón y teclado de Qt y comprobaciones de los formularios. Para guardar una copia elegí una ruta temporal desde la prueba. También abrí una copia del perfil del piloto original en 0.8, verifiqué el mismo documento y cambié el encargo a invierno. «Guardar copia» creó otro presupuesto sin cambiar el de otoño.

![Presupuesto original abierto en la nueva versión](Presupuesto-BJC-0.8.png)

## Qué resultaba confuso y cómo quedó

| Observación durante el trabajo | Cambio en 0.8 | Comprobación |
| --- | --- | --- |
| La ficha de cliente pedía recorrer ocho campos para empezar. | Basta el nombre. Los demás datos se despliegan cuando hacen falta. | Cancelar conserva la agenda. Se puede elegir una ficha que ya existe. |
| Al hacer clic en un servicio o cliente seleccionado, la nueva búsqueda se mezclaba con el nombre anterior. | Un clic selecciona la opción ya elegida. Una búsqueda a medias se puede corregir. | Probé «mate» sobre la rústica y el cambio entre dos clientes. |
| Al sobrescribir 80 se podían juntar las cifras y obtener 80.800. | «Editar cantidad» muestra el valor anterior por separado y anticipa el resultado. | Rechaza cero, decimales y valores sin cambios. Al confirmar 800 quedó la cantidad correcta. |
| Al pulsar entre el 2 y el 5 y escribir 30 se aceptaba un 2.305 % de beneficio. | El primer clic selecciona el valor propuesto en cantidad y porcentaje. Un segundo clic deja corregir una cifra. | En el paquete de Windows comprobé 2.390,70 € al 30 % y 2.298,75 € al volver al 25 %. |
| Había que recordar y escribir la misma tirada por segunda vez. | «Usar 800» propone la cantidad anterior al elegir otro servicio. «Sumar» anticipa el resultado si el servicio ya existe. | Corregí 80 a 800, sumé 200 y deshice el cambio. Quedaron dos líneas de 800, sin duplicar la preparación. En otra oferta comprobé 800 libros y 750 cubiertas por 2.281,25 €. |
| Al guardar aparecía bajo el puntero la opción de abrir información interna. | «Ver PDF del cliente» ocupa ahora el lugar de «Guardar presupuesto». «Costes internos» queda separado en la cabecera. | La oferta y su copia coinciden byte a byte. El texto del PDF excluye coste, beneficio y margen. |
| Abrir el visor externo interrumpía la tarea y podía bloquear el archivo. | Se puede leer, ampliar y guardar la oferta dentro de Gestión. El visor externo queda como opción. | Probé vista ampliada, página completa, copia y reapertura. El original vuelve a estar disponible al cerrar. |
| Cambiar una ficha podía dejar en pantalla un nombre distinto del que figuraba en el PDF anterior. | Un presupuesto modificado ofrece «Guardar copia» y conserva el documento guardado. | Se comprobó el cambio de nombre del cliente y se abrió de nuevo el encargo original. |
| En una ventana estrecha se perdía parte de la referencia. | La vista compacta repite cliente y trabajo junto al precio e identifica el servicio bajo el selector. | Precio y acceso al PDF visibles en las cuatro vistas revisadas. |

## Diseño y lectura

Adapté a Qt para Windows el tratamiento de la luz y las capas descrito en la [presentación de Liquid Glass de Apple](https://developer.apple.com/videos/play/wwdc2025/219/). La barra lateral y el panel del precio refractan el fondo de la propia aplicación. La hoja central permanece clara para leer cifras y nombres. El modo de contraste alto usa paneles opacos y selección instantánea. El efecto es una recreación propia.

Probé la hoja de presupuesto con escalas del 100 %, 125 %, 150 % y 200 %, hasta 924 × 450 puntos de ventana al 200 %. La hoja se pudo usar sin desplazamiento horizontal ni vertical. En ese tamaño, Resumen y Gastos necesitan desplazamiento vertical dentro de su panel. Se comprobó que las cinco acciones situadas bajo el primer tramo quedaban accesibles. Se simuló la preferencia de alto contraste de Qt sin cambiar la configuración del equipo.

**Revisión visual · ship.** La revisión independiente dio por resuelta la identificación del cliente, trabajo y servicio en las cuatro vistas del presupuesto guardado. Ese veredicto se limita a estas pantallas. Queda por observar a la persona que lo usará en su puesto. La última sección del recorrido permite anotar seis tareas y repetirlas sin ayuda.

## Comprobaciones y límites

- Pasaron 94 pruebas automáticas y 15 comprobaciones de interfaz, cinco de presupuesto y diez de gestión. Se revisaron también facturas de demostración, cobros, gastos, tarifas, copias y navegación.
- La revisión de cuatro filas ficticias de EBP creó dos fichas, una inactiva. Excluyó una modificación sin confirmar y una fila errónea. El programa hizo una copia previa. El [puente MCP opcional](../dist/BJC-EBP-MCP-0.8.0.zip) superó sus dos pruebas después de extraerlo en otra carpeta.
- Con 50.000 fichas sintéticas, la lectura tardó 0,78 s, la revisión 1,62 s y el guardado 3,16 s. En la segunda revisión se identificaron como existentes. Una búsqueda de la última ficha tardó 0,017 s. Tiempos medidos en este equipo con ese lote concreto.
- La importación se apoya en [listados locales](ebp.md). Falta confirmar la edición de EBP y contrastar una muestra del sistema de la empresa. No se accedió a su base de datos. El catálogo inicial usa tarifas de ejemplo y la facturación utiliza la serie DEMO.
- Los 23 archivos originales de `output`, `data` y `config` conservaron sus rutas y sus huellas SHA-256. El ZIP de entrega excluye bases de trabajo y documentos históricos.
- El [instalador local](../dist/Instalar-BJC-Gestion-0.8.0.msi) está sin firmar. Se verificaron versión, español, accesos de escritorio e Inicio y configuración por usuario de acuerdo con la [documentación de Windows Installer](https://learn.microsoft.com/en-us/windows/win32/msi/msiinstallperuser). Se compararon los 616 archivos extraídos con la compilación, se arrancó el ejecutable en un perfil temporal y se repitió el encargo cargando sus módulos empaquetados. Queda pendiente instalarlo en el ordenador de destino.

## Repetir las comprobaciones desde desarrollo

Con Python 3.14.2 y las dependencias de [requirements.txt](../requirements.txt), se utilizó PySide6 completo 6.11.2. Para incluir las dos pruebas opcionales se necesita MCP 2.3.0. El empaquetado usa cx-Freeze 8.8.0 y Pillow en Windows. Los comandos se ejecutan desde la raíz del proyecto.

```powershell
$env:PYTHONPATH = (Resolve-Path 'src').Path
$env:QT_QPA_PLATFORM = 'offscreen'
python -m unittest discover -s tests -v
python scripts/check_gui.py
python scripts/check_management_gui.py
python scripts/crear_instalador.py bdist_msi
```

Huella SHA-256 del paquete BJC-Gestion-0.8.0-Windows.zip

```text
ebb61ad20fdbd7b908c380a071104eaa5623c8a197122238598ac64daa948af2
```
