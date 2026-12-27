# Security

## Network trust model

To download registers, `antenati` only talks to the Portale Antenati and hosts it discovers from trusted Antenati content:

- **Gallery input** is pinned to the public portal host, `antenati.cultura.gov.it`, over HTTPS on port 443 only.
- **Manifest and image URLs** discovered from that gallery (or passed directly) may resolve to any public HTTPS host, so the portal's backend/CDN can move without requiring a code update. They are still validated: HTTP, credentials embedded in the URL, non-443 ports, localhost/single-label hostnames and non-public IP destinations are all rejected.
- **Every redirect** is re-validated against the same rules before being followed, up to a limit of 10.

There is one exception, unrelated to downloads: at startup `antenati` asks the GitHub API over HTTPS for the latest `antenati` release. The request carries no information about you, the installed version or your registers, although GitHub sees your IP address as with any connection. It only shows a notice, and the desktop app can open the release page in your browser; it never downloads or runs an update. Set `ANTENATI_NO_UPDATE_CHECK=1` to disable the automatic check. The command line skips it outside an interactive terminal and with `--format json`.

The other exception is the optional `antenati search` command, which sends page images to the service you choose. It tells you who will receive them and asks for confirmation first (`--yes` skips the question):

- **`openrouter`** (default): images go to `openrouter.ai`, which forwards them to the companies running the models. The API key is read from an environment variable, or typed without being shown, and is sent to no other host. It is saved only if you ask, with `antenati key save` or **Remember it on this computer** in the desktop app, and only in the credential store of the operating system, never in a file. `antenati key delete` removes it.
- **`claude`**, **`codex`**: antenati runs the unmodified Claude Code or Codex program already installed and signed in on your computer, which sends the images to Anthropic or OpenAI. antenati never reads their credentials. If you configured an API key for them, usage is charged there, and the command says so.
- **`ollama`**: images go to the Ollama server at `localhost:11434`, and antenati contacts no other host.

Answers contain transcriptions of the pages. They are kept so that a repeated search costs nothing, in the `antenati/search` folder under `%LOCALAPPDATA%` (Windows), `~/Library/Application Support` (macOS) or `~/.local/share` (Linux). You can delete that folder at any time. The `antenati/registers` folder next to it holds the list of your registers, the results and your annotations; it never leaves your computer. `ANTENATI_DATA_DIR` chooses another place for both.

`antenati check` asks Claude Code and Codex whether they are signed in, and `openrouter.ai` whether the API key works; it sends no page.

Generic IIIF support, if added in the future, would use an explicit source profile rather than weakening this trust chain.

## Content integrity

Each downloaded image's declared media type and file signature are checked before the file is atomically promoted to its final name; unsupported types, HTML/text error pages and corrupt or mismatched payloads are rejected before they can land as a "successful" download. Resource ceilings on metadata size, image size, page count, total bytes and in-flight work bound how much a single run can do, as a safety net against anomalous or malformed sources.

The per-image SHA-256 recorded in `.antenati-index.json` (see [README.md](https://github.com/gcerretani/antenati/blob/master/README.md#output-files-and-resume)) lets a later run detect that a local file has changed or is corrupt before reusing it. It is a local-integrity check, not a cryptographic authentication of the data the remote archive served in the first place.

## Supply chain

- Third-party GitHub Actions used in CI/CD are pinned to immutable commit SHAs, with the corresponding release tag kept as a comment.
- [Dependabot](https://github.com/gcerretani/antenati/blob/master/.github/dependabot.yml) opens weekly, grouped pull requests for GitHub Actions and Python dependencies (runtime, dev and release tooling).
- CI runs [`pip-audit`](https://github.com/gcerretani/antenati/blob/master/.github/workflows/security.yml) against runtime and release-tooling dependencies on every push/PR and on a weekly schedule, so known vulnerable dependencies fail the build.
- Release build/packaging tooling (`build`, `pyinstaller`, `cyclonedx-bom`) is pinned to exact versions in `requirements/release.txt`.
- Each PyInstaller executable published in a GitHub release is accompanied by a CycloneDX SBOM (`.cdx.json`) describing its Python dependency tree.
- Release files carry a signed [attestation](https://docs.github.com/actions/security-guides/using-artifact-attestations-to-establish-provenance-for-builds) of the workflow and commit that built them, from version 8.0: `gh attestation verify FILE --repo gcerretani/antenati`.
- PyPI publication uses [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (OIDC); no long-lived PyPI API token is stored in repository secrets.

## Reporting a vulnerability

Please report security issues privately via a [GitHub security advisory](https://github.com/gcerretani/antenati/security/advisories/new) rather than a public issue. If that's not available to you, open an issue on the [issue tracker](https://github.com/gcerretani/antenati/issues) without including exploit details, and we'll follow up privately.

## Desktop app

`antenati-gui` shows a page served by the program itself on `127.0.0.1`, on a port that changes every time. Each request needs a secret that only the window receives, and the exact address of the server, so other web pages cannot use it. The page loads nothing from the internet. Images are served only from the registers in the list, by page number. An API key typed in the app stays in memory until it is closed, unless you ask to remember it. **Connect your account** opens the sign-in of Claude Code or Codex in its own window: antenati sees neither the password nor the credentials.
