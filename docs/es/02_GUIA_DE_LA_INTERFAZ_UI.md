# 2. Guía de la Interfaz

## 2.1 Estado actual

La ventana de escritorio (`cibersoc-ui`) muestra la federación después de ejecutar la demostración. El botón **Ejecutar demostración** la vuelve a ejecutar y actualiza todas las pestañas. El selector de idioma cambia toda la ventana entre en-GB, pt y es.

## 2.2 Sistema visual compartido

Se conservan los módulos que no dependen del dominio:

- `ui/theme.py`: la paleta oscura, la hoja de estilos y los pasos de tamaño de fuente.
- `ui/widgets.py`: botones y cajas de grupo que acortan los textos largos, y el tamaño adaptativo de la ventana.
- `ui/icon.py`: el emblema y el fondo de pantalla en Full HD, exportados en cada idioma.
- `ui/markdown_renderer.py`: renderizado de Markdown para los manuales.

## 2.3 Pestañas

1. **Federación**: unidades, su tipo, el número de miembros y las federaciones a las que se adhiere cada una.
2. **Acuerdos**: la decisión de cada unidad sobre el acuerdo regional, y cuántos miembros quedan eximidos tras una objeción.
3. **Mandatos**: delegados sorteados, la asamblea que envió a cada uno, su situación y sus ciclos.
4. **Asociación y consecuencias**: la última distribución de excedente de la asociación productiva, y el informe técnico consultivo sobre un plan.
5. **Justicia y defensa**: laudos arbitrales, y los compromisos de defensa comunal y de ayuda mutua.
6. **Carta y registro**: los principios rechazados y el registro cronológico.

## 2.4 Idioma

La interfaz sigue uno de tres idiomas: en-GB, pt o es. Todo texto visible para el usuario es una clave en los tres catálogos.
