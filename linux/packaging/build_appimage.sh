#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINUX_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
BUILD_DIR="${LINUX_DIR}/build"
DIST_DIR="${LINUX_DIR}/dist"
APPDIR="${BUILD_DIR}/CuadernoDeZambrano.AppDir"
VENV_DIR="${BUILD_DIR}/venv"
ARCH="$(uname -m)"

echo "==> 1. Preparando entorno virtual de compilación en ${VENV_DIR}"
python3 -m venv "${VENV_DIR}"
source "${VENV_DIR}/bin/activate"
python3 -m pip install --upgrade pip
python3 -m pip install -r "${LINUX_DIR}/requirements.txt"

echo "==> 2. Ejecutando pruebas unitarias antes de empaquetar"
python3 -m unittest discover -s "${LINUX_DIR}/tests" -v

echo "==> 3. Compilando binario autocontenido con PyInstaller"
rm -rf "${BUILD_DIR}/pyinstaller" "${DIST_DIR}" "${APPDIR}"
pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --onedir \
  --name "cuaderno-zambrano" \
  --workpath "${BUILD_DIR}/pyinstaller" \
  --distpath "${DIST_DIR}" \
  --add-data "${LINUX_DIR}/cuaderno_zambrano/assets:assets" \
  --hidden-import "PySide6.QtPrintSupport" \
  --hidden-import "PySide6.QtWebEngineWidgets" \
  --hidden-import "PySide6.QtWebEngineCore" \
  "${LINUX_DIR}/cuaderno_zambrano/main.py"

echo "==> 3b. Excluyendo librerías gráficas y C++ del sistema anfitrión"
find "${DIST_DIR}/cuaderno-zambrano" \( -type f -o -type l \) \( \
  -name "libstdc++.so*" -o \
  -name "libgcc_s.so*" -o \
  -name "libdrm*.so*" -o \
  -name "libGL.so*" -o \
  -name "libGLX*.so*" -o \
  -name "libEGL*.so*" -o \
  -name "libGLdispatch.so*" -o \
  -name "libOpenGL.so*" -o \
  -name "libgbm.so*" \
\) -delete

echo "==> 4. Ensamblando estructura AppDir"
mkdir -p "${APPDIR}/usr/bin" "${APPDIR}/usr/share/applications" "${APPDIR}/usr/share/icons/hicolor/256x256/apps"
cp -r "${DIST_DIR}/cuaderno-zambrano/"* "${APPDIR}/usr/bin/"
cp "${SCRIPT_DIR}/AppRun" "${APPDIR}/AppRun"
chmod +x "${APPDIR}/AppRun"
cp "${SCRIPT_DIR}/cuaderno-zambrano.desktop" "${APPDIR}/cuaderno-zambrano.desktop"
cp "${SCRIPT_DIR}/cuaderno-zambrano.desktop" "${APPDIR}/usr/share/applications/cuaderno-zambrano.desktop"
cp "${LINUX_DIR}/cuaderno_zambrano/assets/cuaderno_zambrano.png" "${APPDIR}/cuaderno-zambrano.png"
cp "${LINUX_DIR}/cuaderno_zambrano/assets/cuaderno_zambrano.png" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/cuaderno-zambrano.png"

echo "==> 5. Obteniendo o localizando appimagetool"
APPIMAGETOOL_BIN="${APPIMAGETOOL:-$(command -v appimagetool || true)}"
if [ -z "${APPIMAGETOOL_BIN}" ]; then
  TOOLS_DIR="${BUILD_DIR}/tools"
  mkdir -p "${TOOLS_DIR}"
  APPIMAGETOOL_BIN="${TOOLS_DIR}/appimagetool-${ARCH}.AppImage"
  if [ ! -f "${APPIMAGETOOL_BIN}" ]; then
    echo "Descargando appimagetool para ${ARCH}..."
    curl -fsSL --retry 3 -o "${APPIMAGETOOL_BIN}" \
      "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "${APPIMAGETOOL_BIN}"
  fi
fi

OUT_APPIMAGE="${LINUX_DIR}/Cuaderno_de_Zambrano-${ARCH}.AppImage"
echo "==> 6. Generando ${OUT_APPIMAGE}"
ARCH="${ARCH}" APPIMAGE_EXTRACT_AND_RUN=1 "${APPIMAGETOOL_BIN}" --no-appstream "${APPDIR}" "${OUT_APPIMAGE}"
chmod +x "${OUT_APPIMAGE}"

echo "✅ AppImage generado correctamente: ${OUT_APPIMAGE}"
