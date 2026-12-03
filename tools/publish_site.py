#!/usr/bin/env python3
"""Put every built manual together as one website, ready for GitHub Pages.

Run it after building the manuals (build.bat, or mkdocs + build_pdf.py for each one).
It copies, for each manuals/<AIRCRAFT>/ that has been built:
    output/<AIRCRAFT>/web_version/   ->  <target>/<AIRCRAFT>/
    output/<AIRCRAFT>/*.pdf          ->  <target>/<AIRCRAFT>/
and writes <target>/index.html, a landing page that lists the manuals with links to the
website and the PDF of each one.

Usage:
    python tools/publish_site.py              # target: output/_publish
    python tools/publish_site.py public       # any other folder (emptied first)

The GitHub workflow runs this and publishes the folder to the gh-pages branch.
Open <target>/index.html in a browser to see locally what would be published.
"""
import html
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANUALS = ROOT / "manuals"
OUTPUT = ROOT / "output"
PAGE_TITLE = "Pilot's Handbooks"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ font-family: "Lato", "Helvetica Neue", Arial, sans-serif; margin: 0; background: #f3f4f6; color: #222; }}
  header {{ background: #1F3A5F; color: #fff; padding: 2rem 1.5rem; }}
  header h1 {{ margin: 0 auto; max-width: 52rem; font-weight: 600; }}
  main {{ max-width: 52rem; margin: 2rem auto; padding: 0 1.5rem; }}
  .manual {{ background: #fff; border-radius: 6px; padding: 1.2rem 1.5rem; margin-bottom: 1rem;
             box-shadow: 0 1px 3px rgba(0,0,0,.12); display: flex; flex-wrap: wrap;
             align-items: center; justify-content: space-between; gap: .8rem; }}
  .manual h2 {{ margin: 0; font-size: 1.25rem; }}
  .manual .id {{ color: #666; font-size: .9rem; }}
  .links a {{ display: inline-block; margin-left: .5rem; padding: .45rem .9rem; border-radius: 4px;
              text-decoration: none; font-weight: 600; }}
  .links .web {{ background: #1F3A5F; color: #fff; }}
  .links .pdf {{ border: 1px solid #1F3A5F; color: #1F3A5F; }}
</style>
</head>
<body>
<header><h1>{title}</h1></header>
<main>
{items}
</main>
</body>
</html>
"""

ITEM = """<section class="manual">
  <div><h2>{name}</h2><div class="id">{manual}</div></div>
  <div class="links">{links}</div>
</section>"""


def site_name(manual_dir):
    try:
        text = (manual_dir / "mkdocs.yml").read_text(encoding="utf-8")
        for line in text.splitlines():  # plain read: mkdocs.yml may hold tags that yaml.safe_load rejects
            if line.startswith("site_name:"):
                value = yaml.safe_load(line.split(":", 1)[1]) or ""
                return str(value)
    except (OSError, yaml.YAMLError):
        pass
    return manual_dir.name


def main():
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else OUTPUT / "_publish"
    if target in (ROOT, OUTPUT, MANUALS) or target in ROOT.parents:
        sys.exit("ERROR: refusing to empty %s; choose a separate folder." % target)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    items, missing = [], []
    for manual_dir in sorted(d for d in MANUALS.iterdir() if (d / "mkdocs.yml").is_file()):
        manual = manual_dir.name
        web = OUTPUT / manual / "web_version"
        pdfs = sorted((OUTPUT / manual).glob("*.pdf"))
        if not (web / "index.html").is_file():
            missing.append(manual)
            continue
        shutil.copytree(web, target / manual)
        links = ['<a class="web" href="%s/index.html">Read online</a>' % manual]
        for pdf in pdfs:
            shutil.copy2(pdf, target / manual / pdf.name)
            links.append('<a class="pdf" href="%s/%s">Download PDF</a>' % (manual, pdf.name))
        items.append(ITEM.format(name=html.escape(site_name(manual_dir)), manual=manual,
                                 links=" ".join(links)))
        print("Added %s%s" % (manual, "" if pdfs else " (no PDF found)"))

    for manual in missing:
        print("WARNING: %s has not been built (no output/%s/web_version/index.html); left out." % (manual, manual))
    if not items:
        sys.exit("ERROR: no built manuals found in output/. Build them first.")
    (target / "index.html").write_text(PAGE.format(title=html.escape(PAGE_TITLE), items="\n".join(items)),
                                       encoding="utf-8")
    (target / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: serve files as they are
    print("Website ready in %s (open index.html to check it)." % target)


if __name__ == "__main__":
    main()
