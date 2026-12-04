#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${VERSION:-1.1.0}"
ARCH="${ARCH:-x86_64}"
APPIMAGETOOL="${APPIMAGETOOL:-}"
APPIMAGE_RUNTIME="${APPIMAGE_RUNTIME:-}"
APP_NAME="linux-health-auditor"
APPDIR="${ROOT_DIR}/build/appimage/${APP_NAME}.AppDir"
OUTPUT_DIR="${ROOT_DIR}/dist/packages"
OUTPUT="${OUTPUT_DIR}/${APP_NAME}-${VERSION}-${ARCH}.AppImage"

if [[ ! "${VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+([+~.-][A-Za-z0-9.+~:-]+)?$ ]]; then
    echo "Invalid AppImage version: ${VERSION}" >&2
    exit 2
fi

GUI_BUNDLE="${ROOT_DIR}/dist/gui/linux-health-auditor"
for required in "${GUI_BUNDLE}/linux-health-auditor" "${ROOT_DIR}/packaging/linux-health-auditor.desktop" "${ROOT_DIR}/packaging/linux-health-auditor.svg"; do
    if [[ ! -e "${required}" ]]; then
        echo "Missing required AppImage input: ${required}" >&2
        echo "Build the GUI with PyInstaller before running this script." >&2
        exit 1
    fi
done

if [[ ! -x "${APPIMAGETOOL}" ]]; then
    echo "APPIMAGETOOL must point to an executable appimagetool binary." >&2
    exit 1
fi

if [[ ! -x "${APPIMAGE_RUNTIME}" ]]; then
    echo "APPIMAGE_RUNTIME must point to an executable AppImage type 2 runtime." >&2
    exit 1
fi

rm -rf "${APPDIR}"
install -d \
    "${APPDIR}/usr/lib/linux-health-auditor/gui" \
    "${APPDIR}/usr/share/applications" \
    "${APPDIR}/usr/share/icons/hicolor/scalable/apps" \
    "${OUTPUT_DIR}"

cp -a "${ROOT_DIR}/dist/gui/." "${APPDIR}/usr/lib/linux-health-auditor/gui/"
sed 's/^Exec=.*/Exec=AppRun/' "${ROOT_DIR}/packaging/linux-health-auditor.desktop" > "${APPDIR}/linux-health-auditor.desktop"
install -m 0644 "${APPDIR}/linux-health-auditor.desktop" "${APPDIR}/usr/share/applications/linux-health-auditor.desktop"
install -m 0644 "${ROOT_DIR}/packaging/linux-health-auditor.svg" "${APPDIR}/linux-health-auditor.svg"
install -m 0644 "${ROOT_DIR}/packaging/linux-health-auditor.svg" "${APPDIR}/usr/share/icons/hicolor/scalable/apps/linux-health-auditor.svg"
ln -sf "linux-health-auditor.svg" "${APPDIR}/.DirIcon"

cat > "${APPDIR}/AppRun" <<'APPRUN'
#!/bin/sh
set -eu
HERE="$(dirname "$(readlink -f "$0")")"
EXECUTABLE="${HERE}/usr/lib/linux-health-auditor/gui/linux-health-auditor/linux-health-auditor"
if [ ! -x "${EXECUTABLE}" ]; then
    echo "Linux Health Auditor executable was not found inside this AppImage." >&2
    exit 1
fi
exec "${EXECUTABLE}" "$@"
APPRUN
chmod 0755 "${APPDIR}/AppRun"

APPIMAGE_EXTRACT_AND_RUN=1 ARCH="${ARCH}" "${APPIMAGETOOL}" --runtime-file "${APPIMAGE_RUNTIME}" "${APPDIR}" "${OUTPUT}"
chmod 0755 "${OUTPUT}"
file "${OUTPUT}"
test -s "${OUTPUT}"

echo "Created: ${OUTPUT}"
