---
description: "Install Antenati on Windows, macOS or Linux, or with pip, to download and search registers of the Portale Antenati."
---

# Install Antenati

Download the file for your system from the [latest release](https://github.com/gcerretani/antenati/releases/latest). It has the app and the `antenati` command: Python is not needed.

=== "Windows"

    1. Download `Antenati-…-windows-x64-setup.exe` and open it.
    2. Follow the steps. No administrator password is needed.
    3. Open **Antenati** from the Start menu.

    To use the terminal too, choose **Also use the "antenati" command in the terminal** while installing.

    !!! note "If “Windows protected your PC” appears"
        The program has no digital signature yet. If the file comes from the official page above, choose **More info** and then **Run anyway**.

    It works on Windows 10 and 11. If Microsoft Edge WebView2, which draws the window, is missing, it is installed by itself.

=== "macOS"

    1. Download `Antenati-…-macos-arm64.dmg` and open it.
    2. Drag **Antenati** to the **Applications** folder.
    3. Open Antenati.

    !!! note "If macOS blocks it"
        The program is not notarized by Apple yet. Open **System Settings → Privacy & Security**, scroll to the message about Antenati and press **Open Anyway**.

    You need a Mac with an Apple processor and macOS 13 or later. For the terminal, make a link:

    ```bash
    sudo ln -s /Applications/Antenati.app/Contents/MacOS/antenati /usr/local/bin/antenati
    ```

=== "Linux"

    **Debian 12, Ubuntu 22.04, Mint 21 or later:** download the `.deb` file and install it.

    ```bash
    sudo apt install ./antenati_*_all.deb
    ```

    **Other distributions:** use `pip`, in the next tab.

=== "pip"

    With Python 3.10 or later:

    ```bash
    pip install antenati
    ```

    It installs the `antenati` command and the app, which opens with `antenati-gui`.

    To keep it apart from other Python programs use [pipx](https://pipx.pypa.io/) or [uv](https://docs.astral.sh/uv/): `uv tool install antenati`. On Linux the app also needs Qt: `pip install "antenati[qt]"`. If the window does not open, on Debian and Ubuntu also run `sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0`.

## Update

The app and the command tell you when a new version is out. Install it over the old one: registers, results and judgements stay. With pip: `pip install --upgrade antenati`.

The check contacts GitHub; to turn it off set the environment variable `ANTENATI_NO_UPDATE_CHECK=1`.

## Check the file you downloaded

Each release has a `SHA256SUMS` file. Compare it with your download:

```bash
certutil -hashfile Antenati-…-setup.exe SHA256   # Windows
shasum -a 256 Antenati-….dmg                     # macOS
sha256sum -c SHA256SUMS --ignore-missing         # Linux
```

From version 8.0 you can also check that GitHub built the file from the code of this project. It takes the [GitHub CLI](https://cli.github.com/), with a GitHub account:

```bash
gh attestation verify Antenati-…-setup.exe --repo gcerretani/antenati
```

This proof does not remove the warnings of Windows and macOS the first time you open the app.

## Uninstall

On Windows use **Settings → Apps**: you are asked whether to delete the list, the results and the judgements too. On macOS move Antenati to the bin; on Linux run `sudo apt remove antenati`. Downloaded images are never touched; where the data are is written in [Problems and privacy](problems.md#privacy).
