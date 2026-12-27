#!/bin/sh
# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
# Make the .deb, for Debian, Ubuntu and Mint: packaging/linux/build.sh VERSION
# It holds only Python code, and runs with the Python, the web engine and the image library of the system, which
# updates them. So one small package is good for every release and processor. Build with the oldest Python supported:
# some libraries need more of the others there.
set -eu
version=$1
here=$(dirname "$0")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
deb=$work/deb lib=$work/deb/usr/lib/antenati

mkdir -p "$deb/DEBIAN" "$lib" "$deb/usr/bin" "$deb/usr/share/applications" "$deb/usr/share/icons/hicolor/256x256/apps" "$deb/usr/share/icons/hicolor/scalable/apps" "$deb/usr/share/doc/antenati" dist
python3 -m pip install --quiet --no-compile --target "$lib" --constraint requirements/installers.txt .
# These come from the packages in Depends.
(cd "$lib" && rm -rf bin PIL pillow-* pillow.libs cryptography cryptography-* cffi cffi-* _cffi_backend* pycparser pycparser-* \
    secretstorage secretstorage-* SecretStorage-* jeepney jeepney-*)
# Faster copies of modules that are there in Python too, and parts of pywebview for Windows and Android.
rm -f "$lib"/*__mypyc*.so "$lib"/charset_normalizer/*.so
rm -rf "$lib/webview/lib"
# As in antenati.spec: Rich colours only Python code.
find "$lib/pygments/lexers" -name '*.py' ! -name __init__.py ! -name _mapping.py ! -name python.py -delete
if find "$lib" -name '*.so*' | grep .; then
    echo 'These files are compiled for one version of Python: leave them out, or take them from the system' >&2
    exit 1
fi

launcher() {
    printf '%s\n' '#!/usr/bin/python3 -I' 'import sys' "sys.path.insert(0, '/usr/lib/antenati')" "from $2 import main" 'main()' > "$deb/usr/bin/$1"
}
launcher antenati antenati.cli
launcher antenati-gui antenati.desktop
cp "$here/antenati.desktop" "$deb/usr/share/applications/"
cp "$here/../icons/antenati.png" "$deb/usr/share/icons/hicolor/256x256/apps/"
cp "$here/../icons/antenati.svg" "$deb/usr/share/icons/hicolor/scalable/apps/"
cp LICENSE "$deb/usr/share/doc/antenati/copyright"

cat > "$deb/DEBIAN/control" <<EOF
Package: antenati
Version: $(echo "$version" | tr '+' '~')
Architecture: all
Maintainer: Giovanni Cerretani <gcerretani@users.noreply.github.com>
Installed-Size: $(du -sk "$deb/usr" | cut -f1)
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, python3-pil, python3-secretstorage
Recommends: gnome-keyring | kwalletmanager
Section: education
Priority: optional
Homepage: https://github.com/gcerretani/antenati
Description: Find surnames in the registers of the Portale Antenati
 Downloads registers from the Italian state genealogy archive and looks for
 surnames in their handwritten pages, with a desktop app and a command line.
EOF
# Compiled when installed, for the Python that is there, or every start would take longer.
cat > "$deb/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
[ "$1" != configure ] || python3 -m compileall -q /usr/lib/antenati || true
EOF
cat > "$deb/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
find /usr/lib/antenati -name __pycache__ -type d -prune -exec rm -rf {} +
EOF
chmod -R u=rwX,go=rX "$deb"
chmod 755 "$deb"/usr/bin/* "$deb/DEBIAN/postinst" "$deb/DEBIAN/prerm"
dpkg-deb --root-owner-group -Zxz -z9 --build "$deb" "dist/antenati_${version}_all.deb"
