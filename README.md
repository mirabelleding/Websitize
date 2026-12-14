# Websitize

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


## Rendering

Document outlines, heading anchors and search indices are derived automatically from Markdown sources. Relative document links resolve to generated HTML pages, and referenced local images are included in the output.

Navigation supports expandable outlines and active section tracking. Code blocks include syntax highlighting and clipboard controls. Math, Mermaid diagrams and syntax highlighting use version-pinned CDN resources. Raw HTML is escaped by default and may be enabled explicitly for trusted sources.

## Deployment

The generated website requires no backend. For GitHub Pages, select GitHub Actions as the deployment source and copy the [example Pages workflow](examples/pages.yml) into `.github/workflows/`. A [sample configuration](examples/websitize.yml) is also provided.

```yaml
- name: Generate website
  run: uvx --from git+https://github.com/mirabelleding/Websitize.git websitize build
```

Upload the generated directory as the Pages artifact. Add `--config` when using a configuration file, and pin the Git URL to a tag or commit for reproducible builds. Generated HTML need not be committed.

## Advent

> During the development of [Aptivi-Laboratoire](https://github.com/mirabelleding/Aptivi-Laboratoire), the documentation expanded to an extent that more structured navigation became necessary. A Markdown-to-website utility seemed like a natural convenience.

## License

MIT License © MI77-LAB
