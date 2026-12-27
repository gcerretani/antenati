# Installers

The release workflow makes one for each system, with the desktop app and the `antenati` command. They contain Python and everything else.

| System | File | Made by |
|---|---|---|
| Windows 10 and 11 | `Antenati-VERSION-windows-x64-setup.exe` | `windows/antenati.iss`, with [Inno Setup](https://jrsoftware.org/isinfo.php) |
| macOS 13 or later, Apple Silicon | `Antenati-VERSION-macos-arm64.dmg` | `macos/build.sh` |
| Debian, Ubuntu, Mint | `antenati_VERSION_amd64.deb` | `linux/build.sh` |
| Other Linux distributions | `Antenati-VERSION-linux-x86_64.AppImage` | `linux/build.sh` |

`pip install antenati` does not depend on any of this.

## Make them on your computer

On the system they are for, from the root of the repository:

```text
pip install ".[desktop]" -r requirements/release.txt     # on Linux also "pywebview[qt]"
pyinstaller --noconfirm packaging/antenati.spec          # dist/antenati, and dist/Antenati.app on macOS
```

Then one of:

```text
ISCC /DVersion=8.0 /DSource=%CD%\dist\antenati /O%CD%\dist packaging\windows\antenati.iss
packaging/macos/build.sh 8.0
packaging/linux/build.sh 8.0 path/to/appimagetool
```

After changing `icons/antenati.svg` run `icons/build.py`.

## What must not change

- `AppId` in `antenati.iss`: with another one an update would become a second installation.
- The name of the package, `antenati`, and the bundle identifier of the macOS app.
- An update or a removal never touches downloaded images, and deletes the list and the results only if the user says so.

## Signatures

The files are not signed yet, so Windows and macOS warn the user the first time.

- **Windows**: the [SignPath Foundation](https://signpath.org/) signs open source programs for free. The owner of the repository applies, publishes a signing policy, and adds a step to the workflow between building and uploading.
- **macOS**: it takes the Apple Developer Program. `macos/build.sh` signs with `SIGN_IDENTITY` and notarizes with `NOTARY_PROFILE`, when they are set.

## Package managers

Once a release with these files is out, they can be offered to winget (`wingetcreate new URL`) and to Homebrew (a cask in a tap of one's own). Both point at the files of the release.
