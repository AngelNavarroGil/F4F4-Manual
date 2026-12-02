# Writing the handbook: guide to the Markdown sources

This guide is for anyone editing the handbook text in `src/`. It describes how the
Markdown is organised, the conventions used so far, and how a page change reaches the
website and the PDF.

For installing and running the tools see [README.md](README.md) (website) and
[pdf/README.md](pdf/README.md) (PDF).

> This file lives at the repository root on purpose. Files inside `src/` are treated by
> MkDocs as website content, so a guide placed there could be published as a page.

## How the pieces fit together

| Part | What it is | Edit by hand? |
|---|---|---|
| `src/` | All handbook text (`.md`) and images | **Yes** |
| `mkdocs.yml` | Site title, page order (`nav:`), theme, enabled Markdown extensions | Yes, when adding or moving pages |
| `custom_theme/` | Small CSS tweaks for the website | Rarely |
| `site/` | Generated website (git-ignored) | **No**, rebuilt by `mkdocs build` |
| `pdf/` | Script and settings that build the PDF from `src/` | Rarely (`pdf/settings.yaml` for options) |
| `.github/workflows/` | Makes GitHub build and publish the site and the PDF | Rarely |
| `requirements.txt` | Python packages (pinned versions) for the site and the PDF | Rarely |

The website and the PDF are both built from the same Markdown files and the same `nav:`
order, so you only write the content once.

## Folder layout

    src/
      index.md                  Front page: picture, disclaimer, contents list
      F4Fb.png                  Front-page picture
      Introduction/             history, flight characteristics, credits
      Specifications/           dimensions, performance, limitations, armament, engine
        img/                    charts used by these pages
      Systems/                  engine, flight and combat controls, electrical
      Cockpit/                  one annotated photo per page
        img/
      Procedures/               checklists: startup, takeoff, landing, shutdown, carrier ops

Each folder matches one group in the `nav:` of `mkdocs.yml` (one chapter in the PDF).
Images live in an `img/` folder next to the pages that use them.

## Adding, moving or renaming a page

1. Create the file in the right folder. Use lowercase words separated by hyphens
   (`engine-management.md`).
2. Start it with a single `# Page Title` line (see "Page structure" below).
3. Add it to `nav:` in `mkdocs.yml`, at the position where it should appear. Both the
   website menu and the PDF follow this order. A page that is not in `nav:` is **left out of
   the PDF** (and is only reachable by direct link on the website). The PDF build prints a warning for such
   a page.
4. Add it to the **Contents** list in `src/index.md`. That list is written by hand and is
   not generated, so it must be kept in sync manually. (The PDF ignores that list and builds
   its own table of contents.)
5. Preview it (next section), then rebuild the PDF if you want it updated.

If you rename or move a file, also fix every link that points to it. Search the repo for the old
file name.

## Previewing and building

    mkdocs serve --livereload      # live preview in the browser, updates as you save
    mkdocs build                   # builds the website into site/
    python pdf/build_pdf.py        # builds pdf/F4F4-handbook.pdf
    python pdf/build_pdf.py --strict   # same, but stops if there is any warning

## Publishing

When you push your changes to `main`, GitHub checks that the site and the PDF build without
warnings and, if so, publishes the website and the PDF (at `/F4F4-handbook.pdf`). If a page has
a problem (a broken link, a page missing from `nav:`...), the run fails and nothing is published,
so run `python pdf/build_pdf.py --strict` on your computer first to see the same messages.
Details are in `pdf/README.md`.

## Page structure

- The first line of every page is one `#` heading: the page title.
- Use `##` for sections and `###` for subsections. Do not skip levels (no `###` directly
  under `#`) and avoid going deeper than `###`; the PDF contents list shows only chapters and
  pages.
- In the PDF, each `nav:` group becomes a numbered chapter, each page a numbered section, and
  your `##` headings become sub-sections. If the first page of a group has the same title as the
  group (as `Procedures/overview.md` does), the PDF merges them into one chapter heading.

## Front page, cover and authors

- The first picture in `src/index.md` becomes the **cover picture** of the PDF, and the text under
  `## Disclaimer` appears as "About this Handbook". The page title and the hand-written contents
  list in `index.md` are not used in the PDF.
- The **authors** on the cover come from the line starting with `**Manual Written By:**` on the
  Credits page. Keep that line in the same format.
- The cover also shows the git revision the PDF was built from, with "(uncommitted changes)" when
  `src/` or `mkdocs.yml` differ from the last commit, and the build date.

## Conventions used so far

These are the patterns the existing pages follow; matching them keeps the handbook uniform.

**Checklists** are bullet lists with a bold label, a colon, then the value:

    - **Fuel valve:** to Main.
    - **Throttle:** 10%.

**Procedures** are plain bullet lists in the order they are performed, under a `## Procedure`
heading.

**Tables** use pipe syntax. Put the units in the header cell, and centre numeric columns with
`:---:` in the separator row:

    | Altitude (ft) | Military Power | Neutral (off) |
    |---|:---:|:---:|
    | Sea Level | 228 | 224 |

In the PDF, tables of up to 30 rows are kept on one page instead of being split.

**Nested lists** are indented by four spaces.

**Links between pages** are relative paths to the `.md` file, optionally with a heading anchor:

    [Engine Controls](./engine-controls.md#propeller)

An anchor is the heading text in lowercase with spaces turned into hyphens (`## Fuel Tanks` is
`#fuel-tanks`). The PDF build warns about links to pages or headings that do not exist.

## Images

- Keep images in the `img/` folder next to the page and reference them relatively:

      ![Left side controls](./img/left-side.jpg){ .wide }

- The **alt text** (inside the square brackets) is used as the figure caption in the PDF, so write
  it as a short caption, e.g. `Left side controls` (the first letter is capitalised automatically).
- `{ .wide }` raises the maximum display width on the website (for photos with small labels). The
  PDF ignores it and fits the image to the page width.
- Prefer JPEG for photos and PNG for charts and diagrams. About 2000 px wide is plenty for the
  screen and for print. Very large files slow down the website. The PDF build shrinks images above
  about 600 KB on its own (this needs Pillow, see `pdf/README.md`), but the website serves the
  original file, and the front-page picture `F4Fb.png` is currently about 8 MB.

## What works on the website and in the PDF

| Markdown feature | Website | PDF |
|---|:---:|:---:|
| Headings, paragraphs, bold, italics | Yes | Yes |
| Bullet and numbered lists, nested lists | Yes | Yes |
| Pipe tables | Yes | Yes |
| Images and links between pages | Yes | Yes |
| `{ .wide }` on images | Yes | Ignored |
| Code blocks (fenced with three backticks) | Yes | Should work, not used yet |
| Admonitions (`!!! note "Title"`) | Yes | **No**: shown as raw text |
| Snippets (`--8<--` file includes) | Yes | **No** |
| Raw HTML | Yes | **No**: avoid |

Admonitions, snippets and some other extensions are enabled in `mkdocs.yml`, so they work on the
website, but the PDF build does not convert them yet. Until it does, avoid them in pages you want
in the PDF.

## Writing tips specific to this toolchain

- Leave a **blank line before a list**; otherwise it may be read as part of the previous paragraph.
- Type inches as a plain straight quote straight after the number (`46.5"`). The PDF build turns
  it into a proper inch mark (″). Any other straight double quote in the PDF becomes a curly
  quote, as in normal typesetting.
- Pages are read as UTF-8, so characters such as `°`, `×` and accented names are fine.
- Do not edit anything in `site/` or the generated PDF by hand; both are overwritten on the next
  build.
