# Building the PDF

`build_pdf.py` turns the Markdown pages in `src/` into one PDF, `F4F4-handbook.pdf`,
using pandoc. It reads the page order and chapter groups from `mkdocs.yml`, so the PDF
always follows the same structure as the website. It never modifies anything in `src/`.

You can build it on your computer (below), and GitHub can also build and publish it
automatically (see "Automatic builds on GitHub").

## One-time setup (your computer)

1. **pandoc**: `winget install --id JohnMacFarlane.Pandoc -e` (or the installer from https://pandoc.org/installing.html). Check with `pandoc --version`.
2. **A PDF engine** (pandoc only converts; the engine makes the PDF). Pick one:
   - **MiKTeX** (recommended on Windows): https://miktex.org/download. Accept
     "install missing packages on-the-fly: Yes" so it fetches what it needs the first time.
     Or: `winget install --id MiKTeX.MiKTeX -e`. Provides `xelatex`.
   - **Typst** (smaller install): `winget install typst`. Needs pandoc 3.1.2 or newer.
     Experimental: untested with this project, and it gets no custom cover page or
     table handling (those are LaTeX features).
3. **Python packages**: from the repository root run `pip install -r requirements.txt`.
   This installs MkDocs, the plugins, PyYAML and Pillow (Pillow lets the build shrink very
   large images, so the PDF is about 2 MB instead of about 7 MB; your originals are never changed).

Open a **new** terminal after installing so the PATH picks up the new programs.

## Build

From the repository root:

    python pdf/build_pdf.py

The result is `pdf/F4F4-handbook.pdf`. The first run with MiKTeX can take a few minutes
while it downloads packages; later runs take about 20 seconds.

**Close the PDF in your viewer before building.** Windows does not let a program overwrite a file
that is open, and the build will stop with a message saying so.

Command-line options (they override `settings.yaml`):

    python pdf/build_pdf.py --strict           # stop (no PDF) if there is any warning
    python pdf/build_pdf.py --engine typst     # choose the engine
    python pdf/build_pdf.py --paper letter     # US Letter instead of A4
    python pdf/build_pdf.py --output C:\temp\test.pdf
    python pdf/build_pdf.py --no-optimize-images   # use images exactly as they are
    python pdf/build_pdf.py --settings other.yaml  # use a different settings file
    python pdf/build_pdf.py --keep-md          # also save pdf/build/combined.md (for debugging)

## Settings: `pdf/settings.yaml`

Everything you are likely to want to change is in `settings.yaml`, with a comment on every line.
The file shows the built-in defaults; delete a line to go back to its default.

| Setting | What it does |
|---|---|
| `title`, `output`, `authors` | document title (default: `site_name`), output file name, authors (default: read from the Credits page) |
| `cover.image`, `cover.show_revision` | cover picture (`auto` = first picture of `index.md`, `none`, or a path inside `src/`); show the git revision |
| `engine`, `paper`, `font_size`, `margin` | PDF engine, A4 or letter, text size, page margins |
| `double_sided`, `numbered_headings`, `toc_depth` | print on both sides, heading numbers, depth of the contents page |
| `tables.keep_together_max_rows` | tables up to this many rows are not split across pages |
| `images.*` | whether and how heavy images are shrunk |
| `strict` | stop on any warning |

Precedence: command line, then `settings.yaml`, then built-in defaults. A mistyped or invalid setting
produces a warning and the default is used (with `strict`, it stops the build, so typos cannot go
unnoticed).

Look and layout details that are not in the settings (fonts, header and footer, cover design, table
text size) are in `header.tex`.

## What it does for you

- **Structure:** page order and chapters come from the `nav:` in `mkdocs.yml`. Each nav group
  becomes a numbered chapter, each page a numbered section.
- **Cover page:** the picture, the title, the authors (read from the `**Manual Written By:**` line
  on the Credits page) and the git revision plus build date. The revision says
  "(uncommitted changes)" when `src/` or `mkdocs.yml` differ from the last commit, so you can tell
  which source a printed copy came from.
- **About this Handbook:** the disclaimer from `index.md`. Its own title and hand-written contents
  list are dropped; the PDF has a real table of contents.
- **Links between pages** (`[Engine Controls](./engine-controls.md#propeller)`) become clickable
  cross-references inside the PDF.
- **Tables** are kept on one page instead of being split (see the setting above).
- **Inches:** `46.5"` is typeset with a real inch mark instead of a curly quote.
- **Figure captions** come from the image alt text, with the first letter capitalised.
- **Images** are resolved relative to each page, as on the website. `{ .wide }` is ignored.
- **Warnings** are printed for: pages listed in `nav:` that do not exist, pages that exist but are
  not in `nav:` (left out of the PDF), links to unknown pages or to headings that do not exist,
  missing images, invalid settings, and anything pandoc itself warns about. External URLs in `nav:`
  are skipped with a note.

## Automatic builds on GitHub

The file `.github/workflows/build.yml` makes GitHub build everything for you:

| When | What happens |
|---|---|
| You push to `main` | The site and the PDF are built and checked (any warning fails the run). If all is well, the website is published to the `gh-pages` branch, **including the PDF at `/F4F4-handbook.pdf`**. This replaces running `mkdocs gh-deploy` yourself. |
| You open a pull request | Same checks, but nothing is published. |
| You push a tag starting with `v` (for example `v1.0`) | Same as `main`, and the PDF is also attached to a GitHub release named after the tag. |
| You click "Run workflow" in the Actions tab | Same as a push to `main`. |

Every run also keeps the PDF as a download ("Artifacts" at the bottom of the run page; GitHub
keeps them for 90 days by default), so you can get a freshly built PDF without installing anything.

To make a release:

    git tag v1.0
    git push origin v1.0

How it works and what to know:

- A run takes a few minutes, mostly installing TeX (not measured on GitHub yet). You can follow it
  in the **Actions** tab of the repository.
- It uses pandoc 3.9 and the package versions in `requirements.txt`, so results do not change
  by surprise. To change the pandoc version, edit `PANDOC_VERSION` in the workflow.
- The PDF is copied into the website only inside the GitHub run; it is never committed to `main`.
  The copy in the `pdf/` folder of the repository is only what you commit yourself.
- The website still needs **Settings > Pages** to serve the `gh-pages` branch (it already does).
- If a run fails, open it in the Actions tab; the failing step shows the same messages you see on
  your computer. To publish even when there are warnings, remove `--strict` from the "Build the PDF"
  step.
- Use either GitHub or your own `mkdocs gh-deploy`, not both: whichever ran last decides what is
  online.

## Known limitations

- Admonitions (`!!! note "..."`), snippets and raw HTML are not converted; they appear as raw text
  or disappear in the PDF.
- A table that does not fit on the rest of a page moves to the next one, which can leave white space.
- Chapters always start on a new page, so some pages are mostly empty.

## Troubleshooting

- `pandoc was not found`: open a new terminal, or reinstall pandoc with "add to PATH".
- `no PDF engine found`: install MiKTeX (see above) and open a new terminal.
- `cannot write ... F4F4-handbook.pdf`: the PDF is open in a viewer; close it and run again.
- `settings.yaml: ...` warnings: check the line named in the message.
- `Missing character` / font errors: the default fonts ship with LaTeX, so this normally means
  a new special character in the text; tell me which and I'll adjust `header.tex`.
- To see exactly what pandoc received, run with `--keep-md` and open `pdf/build/combined.md`
  (you can delete the `pdf/build` folder afterwards).
