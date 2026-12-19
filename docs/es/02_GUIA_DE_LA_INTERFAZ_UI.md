# 2. Guía de la Interfaz

## 2.1 Estado actual

La ventana de escritorio (`cibersoc-ui`) se está reconstruyendo sobre la capa de aplicación. La ventana anterior estaba ligada al modelo antiguo y fue eliminada. Hasta que exista la nueva ventana, la línea de comandos es la interfaz en funcionamiento.

## 2.2 Sistema visual compartido

Se conservan los módulos que no dependen del dominio:

- `ui/theme.py`: la paleta oscura, la hoja de estilos y los pasos de tamaño de fuente.
- `ui/widgets.py`: botones y cajas de grupo que acortan los textos largos, y el tamaño adaptativo de la ventana.
- `ui/icon.py`: el emblema y el fondo de pantalla en Full HD, exportados en cada idioma.
- `ui/markdown_renderer.py`: renderizado de Markdown para los manuales.

## 2.3 Pestañas previstas

La nueva ventana mostrará el dominio en seis vistas:

1. **Federación**: unidades, su tipo y su adhesión a federaciones.
2. **Acuerdos**: la decisión de cada unidad sobre una propuesta, y los miembros eximidos tras una objeción.
3. **Mandatos**: delegados sorteados, su situación y su revocación.
4. **Asociación productiva**: miembros, la última distribución de excedente y la protección de los delegados.
5. **Justicia y defensa**: laudos arbitrales y compromisos de defensa comunal.
6. **Carta y registro**: los principios rechazados y el registro cronológico.

## 2.4 Idioma

La interfaz sigue uno de tres idiomas: en-GB, pt o es. Todo texto visible para el usuario es una clave en los tres catálogos.
