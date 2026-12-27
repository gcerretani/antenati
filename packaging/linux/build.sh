#!/bin/sh
# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
# Make the .deb and the AppImage from dist/antenati: packaging/linux/build.sh VERSION [APPIMAGETOOL]
# Build on the oldest distribution to support: the programs need at least its C library.
set -eu
version=$1 tool=${2:-}
here=$(dirname "$0") source=dist/antenati arch=$(uname -m)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Debian, Ubuntu, Mint
deb=$work/deb
mkdir -p "$deb/DEBIAN" "$deb/opt" "$deb/usr/bin" "$deb/usr/share/applications" "$deb/usr/share/icons/hicolor/256x256/apps" "$deb/usr/share/icons/hicolor/scalable/apps" "$deb/usr/share/doc/antenati"
cp -r "$source" "$deb/opt/antenati"
ln -s /opt/antenati/antenati "$deb/usr/bin/antenati"
ln -s /opt/antenati/AntenatiApp "$deb/usr/bin/antenati-app"
cp "$here/antenati.desktop" "$deb/usr/share/applications/"
cp "$here/../icons/antenati.png" "$deb/usr/share/icons/hicolor/256x256/apps/"
cp "$here/../icons/antenati.svg" "$deb/usr/share/icons/hicolor/scalable/apps/"
cp LICENSE "$deb/usr/share/doc/antenati/copyright"
# What must match the graphics of the system is not in the package: PyInstaller and antenati.spec leave it out.
cat > "$deb/DEBIAN/control" <<EOF
Package: antenati
Version: $(echo "$version" | tr '+' '~')
Architecture: $(dpkg --print-architecture)
Maintainer: Giovanni Cerretani <gcerretani@users.noreply.github.com>
Installed-Size: $(du -sk "$deb/opt" | cut -f1)
Depends: libc6, libstdc++6, libgcc-s1, libgbm1, libegl1, libgl1, libnss3, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-shape0, libxkbcommon-x11-0, libxcb1, libxcb-dri3-0, libdrm2, libwayland-client0, libwayland-cursor0, libwayland-egl1, libwayland-server0, libasound2 | libasound2t64
Recommends: gnome-keyring | kwalletmanager
Section: education
Priority: optional
Homepage: https://github.com/gcerretani/antenati
Description: Find surnames in the registers of the Portale Antenati
 Downloads registers from the Italian state genealogy archive and looks for
 surnames in their handwritten pages, with a desktop app and a command line.
EOF
chmod -R u=rwX,go=rX "$deb"
dpkg-deb --root-owner-group --build "$deb" "dist/antenati_${version}_$(dpkg --print-architecture).deb"

# Any other distribution: one file, to make executable and open
[ -n "$tool" ] || exit 0
app=$work/Antenati.AppDir
mkdir -p "$app"
cp -r "$source" "$app/antenati"
cp "$here/antenati.desktop" "$here/../icons/antenati.png" "$app/"
cat > "$app/AppRun" <<'EOF'
#!/bin/sh
# Without arguments the window opens. With arguments it is the "antenati" command.
here=$(dirname "$(readlink -f "$0")")
[ $# -eq 0 ] && exec "$here/antenati/AntenatiApp"
exec "$here/antenati/antenati" "$@"
EOF
chmod +x "$app/AppRun"
ARCH=$arch APPIMAGE_EXTRACT_AND_RUN=1 "$tool" --no-appstream "$app" "dist/Antenati-$version-linux-$arch.AppImage"
