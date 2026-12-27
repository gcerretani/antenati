#!/bin/sh
# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
# Make the .dmg from dist/Antenati.app: packaging/macos/build.sh VERSION
# With SIGN_IDENTITY (a "Developer ID Application" certificate) and NOTARY_PROFILE it is also signed and notarized;
# without, macOS asks the user to allow it in the settings the first time.
set -eu
version=$1 app=dist/Antenati.app
image=dist/Antenati-$version-macos-$(uname -m).dmg
if [ -n "${SIGN_IDENTITY:-}" ]; then
    codesign --force --deep --options runtime --timestamp --entitlements "$(dirname "$0")/entitlements.plist" --sign "$SIGN_IDENTITY" "$app"
else
    codesign --force --deep --sign - "$app"
fi
codesign --verify --deep --strict "$app"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R "$app" "$work/"
ln -s /Applications "$work/Applications"
hdiutil create -volname Antenati -srcfolder "$work" -format UDZO -ov "$image"
if [ -n "${SIGN_IDENTITY:-}" ] && [ -n "${NOTARY_PROFILE:-}" ]; then
    codesign --sign "$SIGN_IDENTITY" --timestamp "$image"
    xcrun notarytool submit "$image" --keychain-profile "$NOTARY_PROFILE" --wait
    xcrun stapler staple "$image"
fi
