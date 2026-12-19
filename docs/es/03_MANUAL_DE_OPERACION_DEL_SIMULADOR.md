# 3. Manual de Operación

## 3.1 Instalación

```bash
uv sync --all-extras --all-groups
```

Se requiere Python 3.12, 3.13 o 3.14.

## 3.2 Ejecutar la demostración

```bash
uv run cibersoc-sim --locale es
```

El comando monta una federación de cuatro comunas y una asociación productiva con 320 ciudadanos sintéticos, ejecuta la demostración e imprime el registro. El registro muestra, en orden:

1. un acuerdo en la federación regional, en el que una comuna objeta y luego consiente tras una enmienda, una unidad decide con exenciones tras una objeción persistente, y la asociación productiva registra una reserva;
2. delegados sorteados para una comuna y para la asociación productiva, con la prueba verificada;
3. la revocación de un delegado y la conclusión del ciclo;
4. la reintegración del delegado de la asociación productiva a su ingreso anterior;
5. aprendizaje registrado en el registro abierto;
6. un compromiso de defensa comunal y un compromiso de ayuda mutua con otra comuna;
7. un laudo arbitral tras una objeción y una enmienda;
8. un informe técnico consultivo sobre un plan;
9. el reparto igual del excedente entre los miembros;
10. dos rechazos explícitos: el recuento de papeletas, y una federación que intenta mandar sobre una unidad.

Las cifras son entradas ilustrativas.

## 3.3 Idiomas

`--locale` acepta `en-GB`, `pt` o `es`. El informe y el registro se traducen. Las razones de rechazo aparecen en inglés.

## 3.4 Verificar el código

```bash
uv run pyright src/cibersoc
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('src/cibersoc')))"
```

El primer comando verifica los tipos del paquete. El segundo confirma que el código no tiene comentarios ni docstrings.

## 3.5 Ejecutar las pruebas

```bash
QT_QPA_PLATFORM=offscreen uv run pytest
```

La suite cubre todos los módulos con objetos reales, sin mocks. El comando pasa solo cuando la cobertura de líneas y ramas es del 100%.

## 3.6 Verificación de integridad

`audit_project_integrity` comprueba que los archivos obligatorios existen y no están vacíos, incluidos los cuatro manuales en cada idioma.

## 3.7 Ventana de escritorio

```bash
uv run cibersoc-ui
```

La ventana se abre en en-GB y ejecuta la demostración al iniciar. Necesita una pantalla; en una máquina sin pantalla, defina `QT_QPA_PLATFORM=offscreen` para dibujarla sin una.
