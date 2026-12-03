# Aircraft Pilot's Handbooks

Pilot's handbooks written in Markdown and built with MkDocs (website) and pandoc (PDF), using
the same layout as the F-100D manual template. Each aircraft is one folder in `manuals/`
(currently `F4F4` and `F4F3`); the tools in `tools/` are shared by all of them.

## Install

    pip install -r requirements.txt

For the PDF you also need pandoc and MiKTeX: see [tools/pdf/README.md](tools/pdf/README.md).

## Build

Double-click `build.bat` and type the aircraft (for example `F4F4`), or `ALL`. The website goes
to `output/<AIRCRAFT>/web_version/` (open `index.html`) and the PDF to `output/<AIRCRAFT>/`.
Nothing is committed or pushed.

## Live preview in the browser

    mkdocs serve --livereload -f manuals/F4F4/mkdocs.yml

## More

- Writing and organising the pages, adding a new aircraft: [README-markdown.md](README-markdown.md)
- The PDF tool, its settings and the automatic builds on GitHub: [tools/pdf/README.md](tools/pdf/README.md)
