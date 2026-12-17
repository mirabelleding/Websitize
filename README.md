# Websitize

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square)](pyproject.toml)
&nbsp;
[![License](https://img.shields.io/github/license/mirabelleding/Websitize?style=flat-square&label=License)](LICENSE)
</br>
[![Tests](https://img.shields.io/github/actions/workflow/status/mirabelleding/Websitize/tests.yml?branch=main&style=flat-square&label=Tests)](https://github.com/mirabelleding/Websitize/actions/workflows/tests.yml)
&nbsp;
[![Coverage](https://img.shields.io/badge/Coverage-%E2%89%A595%25-green?style=flat-square)](pyproject.toml)

Lightweight, configurable static website generator that transforms Markdown collections into structured, navigable websites.

***Demo:** [Aptivi-Laboratoire documentation](https://mirabelleding.github.io/Aptivi-Laboratoire/)*

## Installation

```bash
pip install git+https://github.com/mirabelleding/Websitize.git
```

Alternatively, install as an isolated CLI tool:

```bash
uv tool install git+https://github.com/mirabelleding/Websitize.git
```

## CLI Reference

Run from the source directory. By default, `README.md` becomes the homepage, and Markdown files under `docs/` are discovered recursively.

```bash
websitize build                            # generate website using defaults
websitize build --config website/config.yml
websitize build --theme mi77               # built-in theme
websitize build --css custom.css           # custom CSS
websitize build --theme mi77 --css custom.css
websitize build --output dist/website      # explicit output directory
websitize build --root path/to/project     # explicit source directory

websitize serve                            # serve generated website
websitize serve --config website/config.yml
websitize serve --port 8080                # custom port
websitize serve --open-browser             # open browser
websitize build serve                      # chained execution
websitize themes                           # list available themes
```

Default output: `build/website/`
Default server: `http://127.0.0.1:8000`


Run `websitize themes` to list available themes. To preview a theme,
run `websitize build --theme <theme-name> serve --open-browser`.

All built-in themes support light and dark modes with automatic
system preference detection. Custom CSS is layered over the
selected theme.

## Configuration

An optional YAML configuration can be specified to customize project metadata, document discovery, ordering and presentation.

```bash
websitize init                     # generate websitize.yml
websitize init path/to/config.yml  # specify destination

websitize build --config websitize.yml
websitize serve --config websitize.yml
```

See the [example configuration](websitize/resources/websitize.yml)
for reference.

### Repository integration

Repository links are optional and independent of website deployment.
By default, `project.repository: auto` resolves the Git origin remote,
and `project.revision: null` resolves the current commit (or `HEAD`).
Set `repository` to an explicit HTTP(S) or SSH repository URL, or to
`null` to omit repository links. Unresolvable automatic remotes do not
prevent local generation.

```yaml
project:
  repository: auto
  revision: null
  links:
    file: "{repository}/blob/{revision}/{path}"
    directory: "{repository}/tree/{revision}/{path}"
  repository_icon: github
```

The URL templates default to GitHub conventions. Customize them to
match the repository's web URL structure. Each template starts with
`{repository}` followed by `/`, `?` or `#`, and includes `{path}`.
`{revision}` is optional. The repository URL is normalized, and revision
and source-root-relative path values are URL-encoded before substitution.
SSH remotes are converted to HTTPS URLs without credentials or SSH ports;
use an explicit web URL if the web endpoint differs from the Git remote.

Set `repository_icon: null` to hide the icon while retaining the link,
or specify a trusted local image relative to the source root. The image
is included in the generated website.

## Rendering

Document outlines, heading anchors and search indices are derived automatically from Markdown sources. Relative document links resolve to generated HTML pages, and referenced local images are included in the output.

Navigation supports expandable outlines and active section tracking. Code blocks include syntax highlighting and clipboard controls. Math, Mermaid diagrams and syntax highlighting use version-pinned CDN resources. Raw HTML is escaped by default and may be enabled explicitly for trusted sources.

## Deployment

The generated website requires no backend and can be deployed to any static web server. Generate a GitHub Pages deployment workflow *(pages.yml)* from the repository root:

```bash
websitize init --gh-pages
```

Select GitHub Actions as the deployment source in `Settings` → `Pages`, then commit and push the configuration and workflow. Generated HTML need not be committed.

## Advent

> During the development of [Aptivi-Laboratoire](https://github.com/mirabelleding/Aptivi-Laboratoire), the documentation expanded to an extent that more structured navigation became necessary. A Markdown-to-website utility seemed like a natural convenience.

## License

MIT License © MI77-LAB
