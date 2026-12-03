# Writing the handbook: guide to the Markdown sources

This guide is for anyone editing the text of a manual, in `manuals/<AIRCRAFT>/content/`
(for example `manuals/F4F4/content/`). It describes how the Markdown is organised, the
conventions used so far, and how a page change reaches the website and the PDF.

For installing and running the tools see [README.md](README.md) (website) and
[tools/pdf/README.md](tools/pdf/README.md) (PDF).

> This file lives at the repository root on purpose. Files inside a `content/` folder are
> treated by MkDocs as website content, so a guide placed there could be published as a page.

## How the pieces fit together

The repository holds several aircraft manuals that share the same tools. Each manual is one
folder in `manuals/`; everything shared is in `tools/`; everything the build creates goes to
`output/`.

| Part | What it is | Edit by hand? |
|---|---|---|
| `manuals/<AIRCRAFT>/content/` | All text (`.md`) and images of that manual | **Yes** |
| `manuals/<AIRCRAFT>/mkdocs.yml` | That manual's title (`site_name`), page order (`nav:`) and folders | Yes, when adding or moving pages |
| `manuals/<AIRCRAFT>/pdf-settings.yaml` | PDF settings for that manual only (optional) | Rarely |
| `tools/mkdocs-base.yml` | Settings shared by all manuals: theme, plugins, Markdown extensions | Rarely |
| `tools/theme/` | Small CSS tweaks for the websites | Rarely |
| `tools/pdf/` | Script and shared settings that build the PDFs | Rarely (`tools/pdf/settings.yaml` for options) |
| `tools/publish_site.py` | Puts all built manuals together with a landing page (used by GitHub) | Rarely |
| `output/` | Generated websites and PDFs (git-ignored) | **No**, rebuilt by `build.bat` |
| `build.bat` | Builds the website and the PDF of a manual on your computer | No |
| `.github/workflows/` | Makes GitHub build and publish all manuals | Rarely |
| `requirements.txt` | Python packages (pinned versions) for the sites and the PDFs | Rarely |

The website and the PDF of a manual are both built from the same Markdown files and the same
`nav:` order, so you only write the content once.

## Folder layout

    build.bat                       Builds a manual (asks which one)
    manuals/
      F4F4/
        mkdocs.yml                  Title, page order (nav:), folders
        pdf-settings.yaml           PDF settings for this manual only (optional)
        content/
          index.md                  Front page: picture, disclaimer, contents list
          F4Fb.png                  Front-page picture
          Introduction/             history, flight characteristics, credits
          Specifications/           dimensions, performance, limitations, armament, engine
            img/                    charts used by these pages
          Systems/                  engine, flight and combat controls, electrical
          Cockpit/                  one annotated photo per page
            img/
          Procedures/               checklists: startup, takeoff, landing, shutdown, carrier ops
      F4F3/                         Same layout (currently a copy of F4F4, to be rewritten)
    tools/
      mkdocs-base.yml               Shared website settings
      theme/                        Shared CSS
      pdf/                          PDF tool and shared PDF settings
      publish_site.py               Landing page + all manuals, for GitHub Pages
    output/                         Built files (not committed)
      F4F4/
        web_version/                The website: open index.html
        F4F4-handbook.pdf
      F4F3/
        ...

Inside a manual, each folder matches one group in the `nav:` of its `mkdocs.yml` (one chapter
in the PDF). Images live in an `img/` folder next to the pages that use them.

## Adding a new aircraft manual

1. Copy an existing manual folder, e.g. `manuals/F4F4` to `manuals/P51D`. The folder name is
   the manual's short name: it is what you type in `build.bat`, and it names the output folder,
   the PDF (`P51D-handbook.pdf`) and the web address (`/P51D/`).
2. In the new `mkdocs.yml`, change `site_name` and the folder name in `site_dir`
   (`../../output/P51D/web_version`).
3. Change the title line at the top of `content/index.md`, then rewrite the pages.

`build.bat` and GitHub pick the new manual up automatically.

## Adding, moving or renaming a page

1. Create the file in the right folder. Use lowercase words separated by hyphens
   (`engine-management.md`).
2. Start it with a single `# Page Title` line (see "Page structure" below).
3. Add it to `nav:` in the manual's `mkdocs.yml`, at the position where it should appear. Both the
   website menu and the PDF follow this order. A page that is not in `nav:` is **left out of
   the PDF** (and is only reachable by direct link on the website). The PDF build prints a warning for such
   a page.
4. Add it to the **Contents** list in `content/index.md`. That list is written by hand and is
   not generated, so it must be kept in sync manually. (The PDF ignores that list and builds
   its own table of contents.)
5. Preview it (next section), then rebuild the PDF if you want it updated.

If you rename or move a file, also fix every link that points to it. Search the manual's folder
for the old file name.

## Previewing and building

Double-click `build.bat` and type the manual's name (or `ALL`). It builds the website into
`output/<AIRCRAFT>/web_version/` and the PDF into `output/<AIRCRAFT>/`. From a terminal:

    build.bat F4F4                 # website + PDF of one manual
    build.bat all                  # every manual
    build.bat F4F4 strict          # stop if there is any warning (the checks GitHub runs)

Live preview in the browser while you write (updates as you save):

    mkdocs serve --livereload -f manuals/F4F4/mkdocs.yml

## Publishing

When you push your changes to `main`, GitHub checks that every manual's site and PDF build
without warnings and, if so, publishes them: a landing page at the root of the website listing
the manuals, and each manual at `/<AIRCRAFT>/` with its PDF. If a page has a problem (a broken
link, a page missing from `nav:`...), the run fails and nothing is published, so run
`build.bat <AIRCRAFT> strict` on your computer first to see the same messages.
Details are in `tools/pdf/README.md`.

## Page structure

- The first line of every page is one `#` heading: the page title.
- Use `##` for sections and `###` for subsections. Do not skip levels (no `###` directly
  under `#`) and avoid going deeper than `###`; the PDF contents list shows only chapters and
  pages.
- In the PDF, each `nav:` group becomes a numbered chapter, each page a numbered section, and
  your `##` headings become sub-sections. If the first page of a group has the same title as the
  group (as `Procedures/overview.md` does), the PDF merges them into one chapter heading.

## Front page, cover and authors

- The first picture in `content/index.md` becomes the **cover picture** of the PDF, and the text under
  `## Disclaimer` appears as "About this Handbook". The page title and the hand-written contents
  list in `index.md` are not used in the PDF.
- The **authors** on the cover come from the line starting with `**Manual Written By:**` on the
  Credits page. Keep that line in the same format.
- The cover also shows the git revision the PDF was built from, with "(uncommitted changes)" when
  the manual's folder or the PDF settings differ from the last commit, and the build date.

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
  about 600 KB on its own (this needs Pillow, see `tools/pdf/README.md`), but the website serves the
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

Admonitions, snippets and some other extensions are enabled in `tools/mkdocs-base.yml`, so they work on the
website, but the PDF build does not convert them yet. Until it does, avoid them in pages you want
in the PDF.

## Writing tips specific to this toolchain

- Leave a **blank line before a list**; otherwise it may be read as part of the previous paragraph.
- Type inches as a plain straight quote straight after the number (`46.5"`). The PDF build turns
  it into a proper inch mark (″). Any other straight double quote in the PDF becomes a curly
  quote, as in normal typesetting.
- Pages are read as UTF-8, so characters such as `°`, `×` and accented names are fine.
- Do not edit anything in `output/` by hand; it is overwritten on the next build.
