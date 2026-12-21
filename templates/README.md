# Plantillas

factura_base.pdf procede del PDF aportado por el usuario, Factura A_FA260184.pdf (30/09/2026). Conserva su página A4 de 595,28 × 841,89 puntos, el logotipo, el título, las tablas oliva, los trazos y las etiquetas fijas.

Se eliminaron mediante redacción de texto los datos del cliente, número, fechas, condiciones, líneas, importes, datos del emisor y paginación; se conservaron imágenes y gráficos. Los campos del emisor se trasladaron a config/empresa.json. Se limpiaron metadatos y objetos no utilizados. El original con datos del cliente no se copia al repositorio.

- SHA-256 del original: 97acef2f76ca01de192f2149c0cbd4e92dac013bf5f16eea258a5861b980b05a.
- SHA-256 de la base: e70a8775ee65c6250992136281ec3f5db52f9b9f339109a3e7fa4f31679a944d.

invoice.py rellena las posiciones con Arial y Microsoft Sans Serif de Windows, incorporadas al PDF como subconjuntos. La factura mantiene el logotipo del modelo; la interfaz principal usa el PNG optimizado de assets/brand/.

La vista previa rasteriza el mismo PDF vectorial que se guardará. Sus zonas editables comparten las coordenadas de los campos y no se exportan. El texto del PDF final sigue siendo seleccionable.

presupuesto.html.tpl es el resumen interno con costes y beneficio. No se utiliza como factura.
