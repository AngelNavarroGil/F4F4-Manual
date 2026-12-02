# Building the PDF

`build_pdf.py` turns the Markdown pages in `src/` into one PDF, `F4F4-handbook.pdf`,
using pandoc. It reads the page order and chapter groups from `mkdocs.yml`, so the PDF
always follows the same structure as the website. It never modifies anything in `src/`.

## One-time setup

1. **pandoc**: `winget install --id JohnMacFarlane.Pandoc -e` (or the installer from https://pandoc.org/installing.html). Check with `pandoc --version`.
2. **A PDF engine** (pandoc only converts; the engine makes the PDF). Pick one:
   - **MiKTeX** (recommended on Windows): https://miktex.org/download. Accept
     "install missing packages on-the-fly: Yes" so it fetches what it needs the first time.
     Or: `winget install --id MiKTeX.MiKTeX -e`. Provides `xelatex`.
   - **Typst** (smaller install): `winget install typst`. Needs pandoc 3.1.2 or newer.
     Untested with this project, so treat as experimental.
3. **Python 3 with PyYAML**: both come with MkDocs (`pip install mkdocs mkdocs-print-site-plugin`).

Open a **new** terminal after installing so the PATH picks up the new programs.

## Build

From the repository root:

    python pdf/build_pdf.py

The result is `pdf/F4F4-handbook.pdf`. The first run with MiKTeX can take a few minutes
while it downloads packages; later runs take seconds.

Options:

    python pdf/build_pdf.py --engine typst     # choose the engine (default: auto)
    python pdf/build_pdf.py --paper letter     # US Letter instead of A4
    python pdf/build_pdf.py --output C:\temp\test.pdf
    python pdf/build_pdf.py --keep-md          # also save pdf/build/combined.md (for debugging)

## What it does for you

- Page order and chapters come from the `nav:` in `mkdocs.yml`. Add a page there and it
  appears in the PDF.
- Each nav group (Introduction, Specifications, ...) becomes a numbered chapter; each page
  becomes a section.
- `index.md` contributes only its picture and disclaimer ("About this Handbook"); its
  hand-written contents list is replaced by an automatic table of contents.
- Links between pages (`[Engine Controls](./engine-controls.md#propeller)`) become clickable
  cross-references inside the PDF.
- Images are resolved relative to each page, as on the website. `{ .wide }` is ignored.

## Adjusting the look

| To change | Edit |
|---|---|
| Page size, margins, font size, numbering, table-of-contents depth | the `cmd` list in `build_pdf.py` |
| Fonts, header/footer, table text size, figure placement | `header.tex` |
| Title, date | `site_name` in `mkdocs.yml` / today's date (automatic) |

Typical tweaks: remove `"--number-sections"` for unnumbered headings; remove
`"classoption=oneside"` for double-sided printing; change `--toc-depth=2` to `3` for a
more detailed contents page.

## Troubleshooting

- `pandoc was not found`: open a new terminal, or reinstall pandoc with "add to PATH".
- `no PDF engine found`: install MiKTeX (see above) and open a new terminal.
- `Missing character` / font errors: the default fonts ship with LaTeX, so this normally means
  a new special character in the text; tell me which and I'll adjust `header.tex`.
- To see exactly what pandoc received, run with `--keep-md` and open `pdf/build/combined.md`.
