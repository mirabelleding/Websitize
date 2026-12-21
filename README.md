# Websitize

[![PyPI](https://img.shields.io/pypi/v/websitize?style=flat-square&label=PyPI)](https://pypi.org/project/websitize/)
&nbsp;
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square)](pyproject.toml)
&nbsp;
[![License](https://img.shields.io/github/license/mirabelleding/Websitize?style=flat-square&label=License)](LICENSE)
</br>
[![Tests](https://img.shields.io/github/actions/workflow/status/mirabelleding/Websitize/tests.yml?branch=main&style=flat-square&label=Tests)](https://github.com/mirabelleding/Websitize/actions/workflows/tests.yml)
&nbsp;
[![Coverage](https://img.shields.io/badge/Coverage-%E2%89%A595%25-green?style=flat-square)](pyproject.toml)

Lightweight, configurable static website generator that transforms Markdown collections into structured, navigable websites.

***Documentation-Web showcases:***
- [Aptivi-Laboratoire](https://mirabelleding.github.io/Aptivi-Laboratoire/)
- [Stochasticity-Engine](https://mirabelleding.github.io/Stochasticity-Engine/)
- [AlchemyReflection](https://mirabelleding.github.io/AlchemyReflection/)

## Installation

```bash
pip install websitize
```

Alternatively, install as an isolated CLI tool:

```bash
uv tool install websitize
```

To install the latest development version directly from GitHub:

```bash
pip install git+https://github.com/mirabelleding/Websitize.git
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
Default server: `http://127.0.0.1:7777`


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

### Document groups

Use `source.order` to place related documents under an expandable sidebar
group without changing their source paths or generated URLs:

```yaml
source:
  order:
    - docs/Architecture.md
    - group: Development
      documents:
        - docs/CONTRIBUTING.md
        - docs/CHANGELOG.md
```

Only discovered documents appear in groups. The first occurrence of a
document determines its position, groups with no discovered documents
are omitted, and unlisted documents are appended alphabetically.
The entry document remains first.
Groups are collapsed by default and expand automatically when one of their
documents is active.


### Repository integration

The header links the project title to its repository, or to the homepage
when no repository is configured. Set `project.namespace_url` to link the
namespace to a profile, organisation or other website.

Repository URL templates default to GitHub conventions and can be customized for alternative repository structures. Supported placeholders are `{repository}`, `{revision}` and `{path}`.

Set `repository_icon: null` to hide the icon, or specify a local image path relative to the source root.

```yaml
project:
  repository: auto
  revision: null
  links:
    file: "{repository}/blob/{revision}/{path}"
    directory: "{repository}/tree/{revision}/{path}"
  repository_icon: github
```

## Rendering

- Hierarchical document navigation, heading anchors and section-level search.
- Automatic rewriting of relative links and inclusion of local images.
- Syntax highlighting, clipboard controls, mathematical notation and interactive Mermaid diagrams.
- HTML sanitization by default, with configurable trusted HTML rendering.

## Deployment

The generated website requires no backend and can be deployed to any static web server.

For GitHub Pages, generate a deployment workflow:

```bash
websitize init --gh-pages
```

Select GitHub Actions under `Settings` → `Pages`, then commit and push the configuration and workflow.

## Advent

> During the development of [Aptivi-Laboratoire](https://github.com/mirabelleding/Aptivi-Laboratoire), the documentation expanded to an extent that more structured navigation became necessary. A Markdown-to-website utility seemed like a natural convenience.

## License

MIT License © MI77-LAB
