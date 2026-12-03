#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${VERSION:-1.1.0}"
ARCH="${ARCH:-$(dpkg --print-architecture)}"
PACKAGE_NAME="linux-health-auditor"
BUILD_ROOT="${ROOT_DIR}/build/deb"
PACKAGE_ROOT="${BUILD_ROOT}/${PACKAGE_NAME}"

if [[ ! "${VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+([+~.-][A-Za-z0-9.+~:-]+)?$ ]]; then
    echo "Invalid Debian package version: ${VERSION}" >&2
    exit 2
fi

for required in \
    "${ROOT_DIR}/dist/gui/linux-health-auditor" \
    "${ROOT_DIR}/dist/cli/linux-health-auditor-cli"; do
    if [[ ! -x "${required}" ]]; then
        echo "Missing packaged executable: ${required}" >&2
        echo "Build the GUI and CLI with PyInstaller before running this script." >&2
        exit 1
    fi
done

rm -rf "${PACKAGE_ROOT}"
install -d \
    "${PACKAGE_ROOT}/DEBIAN" \
    "${PACKAGE_ROOT}/usr/lib/linux-health-auditor/gui" \
    "${PACKAGE_ROOT}/usr/lib/linux-health-auditor/cli" \
    "${PACKAGE_ROOT}/usr/bin" \
    "${PACKAGE_ROOT}/usr/share/applications" \
    "${PACKAGE_ROOT}/usr/share/icons/hicolor/scalable/apps"

cp -a "${ROOT_DIR}/dist/gui/." "${PACKAGE_ROOT}/usr/lib/linux-health-auditor/gui/"
cp -a "${ROOT_DIR}/dist/cli/." "${PACKAGE_ROOT}/usr/lib/linux-health-auditor/cli/"
install -m 0755 "${ROOT_DIR}/packaging/linux-health-auditor" "${PACKAGE_ROOT}/usr/bin/linux-health-auditor"
install -m 0755 "${ROOT_DIR}/packaging/linux-health-auditor-cli" "${PACKAGE_ROOT}/usr/bin/linux-health-auditor-cli"
install -m 0644 "${ROOT_DIR}/packaging/linux-health-auditor.desktop" "${PACKAGE_ROOT}/usr/share/applications/linux-health-auditor.desktop"
install -m 0644 "${ROOT_DIR}/packaging/linux-health-auditor.svg" "${PACKAGE_ROOT}/usr/share/icons/hicolor/scalable/apps/linux-health-auditor.svg"

cat > "${PACKAGE_ROOT}/DEBIAN/control" <<EOF
Package: ${PACKAGE_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: DvvvMC
Depends: libc6, libstdc++6, libgcc-s1, libglib2.0-0, libx11-6, libxcb1, libxkbcommon0, libegl1, libgl1, libdbus-1-3, libfontconfig1, libfreetype6, libxrender1, libxi6, libxext6, libxfixes3, libxrandr2, libxcomposite1, libxcursor1, libxdamage1, libxinerama1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-xinerama0, libxcb-xkb1, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1
Description: Read-only Linux system health auditing
 Linux Health Auditor inspects system information, disks, services,
 users, network configuration and login history. It provides a GUI,
 CLI and Markdown reporting without changing the audited system.
EOF

install -d "${ROOT_DIR}/dist/packages"
dpkg-deb --root-owner-group --build "${PACKAGE_ROOT}" \
    "${ROOT_DIR}/dist/packages/${PACKAGE_NAME}_${VERSION}_${ARCH}.deb"

echo "Created: ${ROOT_DIR}/dist/packages/${PACKAGE_NAME}_${VERSION}_${ARCH}.deb"
