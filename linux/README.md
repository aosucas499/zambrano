# Cuaderno de Zambrano — Edición Linux (PySide6 + AppImage)

Versión nativa para escritorio Linux desarrollada en **Python 3 + Qt6 (PySide6)** con **paridad completa 1:1** respecto a la aplicación Android e intercambio bidireccional directo mediante el archivo de copia de seguridad **`.json`**.

## Características principales

- **100% Local y Privado**: Todos los datos se almacenan en SQLite local (`~/.local/share/cuaderno-zambrano/cuaderno.db`), sin nube ni conexión a internet.
- **Ida y vuelta directa con Android**:
  - Abre directamente cualquier archivo `copia_seguridad_cuaderno_zambrano_*.json` generado en Android (`Abrir Copia (.json)` o pasando la ruta como argumento).
  - Modifica en Linux con teclado y pantalla grande (diario, horario, caritas, observaciones, actividades y calificaciones).
  - Exporta un nuevo `.json` desde Linux y restáuralo en el móvil Android sin perder identificadores ni relaciones.
- **Módulos completos incluidos**:
  - **Diario de Clases**: Navegación por fechas, calendario, sincronización automática con el horario del docente, edición de actividades/observaciones, marcado de realizada, copia formateada para **WhatsApp** y exportación **PDF A4**.
  - **Alumnado y Conducta**: Búsqueda instantánea, filtrado por unidad/grupo, caritas positivas/negativas (`+1`/`-1`), observaciones y ficha histórica completa por alumno.
  - **Evaluación LOMLOE (`ce_primaria.csv`)**: Catálogo oficial de criterios precargado, **Registro Global** con la media global al lado de cada alumno y **Informe PDF Global** en A4 apaisado, más vista **Por SdAs (`SdA 1`..`SdA 12`)**, creación/calificación de actividades y exportación **Copiar Séneca** (portapapeles tabulado + CSV UTF-8 BOM).
  - **Claustro e Importadores CSV**: Directorio docente con copia de email y apertura de correo, importadores compatibles con **FET (`horario.csv`)**, **Séneca (`RegAlum.csv` / `RegMisAlu.csv`)** con asignación de áreas por unidad, y **Claustro (`RelPerCen.csv`)** con detección automática UTF-8 / ISO-8859-15.

## Ejecutar en modo desarrollo (Python)

```bash
cd linux
python3 -m venv .venv
source .venv/bin/activate
pip install PySide6
python3 -m cuaderno_zambrano.main
```

También puedes abrir directamente una copia de seguridad desde la terminal:

```bash
python3 -m cuaderno_zambrano.main /ruta/a/copia_seguridad_cuaderno_zambrano.json
```

## Ejecutar pruebas unitarias

```bash
cd linux
python3 -m unittest discover -s tests -v
```

## Generar el archivo `.AppImage`

En cualquier equipo Linux (`x86_64` o `aarch64`):

```bash
cd linux
chmod +x packaging/build_appimage.sh
./packaging/build_appimage.sh
```

El script creará el ejecutable portable `linux/Cuaderno_de_Zambrano-x86_64.AppImage`, listo para ejecutar con doble clic o desde terminal:

```bash
./Cuaderno_de_Zambrano-x86_64.AppImage
```
