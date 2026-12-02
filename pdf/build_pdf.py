#!/usr/bin/env python3
"""Build the handbook PDF from the Markdown sources with pandoc.

Reads the page order and chapter groups from mkdocs.yml, combines the pages
into one temporary Markdown document (the files in src/ are never modified),
and runs pandoc on it.

Usage (from anywhere):
    python pdf/build_pdf.py
    python pdf/build_pdf.py --engine typst
    python pdf/build_pdf.py --keep-md        # also save pdf/build/combined.md for debugging

Needs: Python 3 + PyYAML (installed with MkDocs), pandoc, and a PDF engine
(xelatex from MiKTeX/TeX Live, or typst). See pdf/README.md.
"""
import argparse
import datetime
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s#]+\.md)(#[^)\s]*)?\)")
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)(\{[^}]*\})?")


def slugify(text):
    text = re.sub(r"\{[^}]*\}", "", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_]+", "-", text).strip("-")


def page_id(path):
    return "p-" + slugify(path[:-3].replace("/", "-"))


# ---------------------------------------------------------------- nav parsing
def parse_nav(items):
    """mkdocs nav -> list of ('page', title, path) / ('group', title, children)."""
    nodes = []
    for item in items:
        if isinstance(item, str):
            nodes.append(("page", None, posixpath.normpath(item)))
        else:
            for title, value in item.items():
                if isinstance(value, str):
                    nodes.append(("page", title, posixpath.normpath(value)))
                else:
                    nodes.append(("group", title, parse_nav(value)))
    return nodes


def all_pages(nodes):
    for kind, _title, value in nodes:
        if kind == "page":
            yield value
        else:
            yield from all_pages(value)


# ------------------------------------------------------------ page rendering
class Builder:
    def __init__(self, docs_dir, nodes):
        self.docs = docs_dir
        self.nodes = nodes
        self.pages = list(all_pages(nodes))
        self.page_ids = {p: page_id(p) for p in self.pages}
        self.warnings = []
        # Links such as other-page.md#heading need an explicit id on that heading.
        self.wanted = set()
        for p in self.pages:
            for m in LINK_RE.finditer(self.read(p)):
                if m.group(3):
                    target = self.resolve(p, m.group(2))
                    self.wanted.add((target, slugify(m.group(3)[1:])))

    def read(self, rel):
        return (self.docs / rel).read_text(encoding="utf-8")

    @staticmethod
    def resolve(current, target):
        return posixpath.normpath(posixpath.join(posixpath.dirname(current), target))

    def first_h1(self, rel):
        in_fence = False
        for line in self.read(rel).splitlines():
            if FENCE_RE.match(line):
                in_fence = not in_fence
            m = None if in_fence else HEADING_RE.match(line)
            if m:
                return m.group(2) if len(m.group(1)) == 1 else None
        return None

    def fix_inline(self, line, current):
        def link(m):
            target = self.resolve(current, m.group(2))
            if target not in self.page_ids:
                self.warnings.append("%s: link to unknown page %s" % (current, m.group(2)))
                return m.group(1)
            if m.group(3):
                return "[%s](#%s-%s)" % (m.group(1), self.page_ids[target], slugify(m.group(3)[1:]))
            return "[%s](#%s)" % (m.group(1), self.page_ids[target])

        def image(m):
            src = m.group(2)
            if not re.match(r"^(https?:|/)", src):
                src = self.resolve(current, src)
            return "![%s](%s)" % (m.group(1), src)

        return IMAGE_RE.sub(image, LINK_RE.sub(link, line))

    def render_page(self, rel, shift, drop_h1=False, heading_id=None):
        out, in_fence, seen_h1 = [], False, False
        for line in self.read(rel).splitlines():
            if FENCE_RE.match(line):
                in_fence = not in_fence
                out.append(line)
                continue
            m = None if in_fence else HEADING_RE.match(line)
            if not m:
                out.append(line if in_fence else self.fix_inline(line, rel))
                continue
            level, text = len(m.group(1)), self.fix_inline(m.group(2), rel)
            if level == 1 and not seen_h1:
                seen_h1 = True
                if drop_h1:
                    continue
                out.append("%s %s {#%s}" % ("#" * min(6, 1 + shift), text, heading_id or self.page_ids[rel]))
                continue
            attr = ""
            if (rel, slugify(text)) in self.wanted:
                attr = " {#%s-%s}" % (self.page_ids[rel], slugify(text))
            out.append("%s %s%s" % ("#" * min(6, level + shift), text, attr))
        return "\n".join(out).strip() + "\n"

    def render_front_page(self, rel):
        """index.md: keep the picture and disclaimer, drop its own title and contents list
        (the PDF generates a real table of contents)."""
        out, skipping, in_fence = [], False, False
        for line in self.read(rel).splitlines():
            if FENCE_RE.match(line):
                in_fence = not in_fence
            m = None if in_fence else HEADING_RE.match(line)
            if m:
                level, text = len(m.group(1)), m.group(2)
                if level == 1:
                    continue
                skipping = text.strip().lower() == "contents"
                if skipping:
                    continue
                out.append("%s %s {.unnumbered}" % (m.group(1), text))
                continue
            if not skipping:
                out.append(self.fix_inline(line, rel))
        body = "\n".join(out).strip()
        return "# About this Handbook {#%s .unnumbered}\n\n%s\n" % (self.page_ids.get(rel, page_id(rel)), body)

    def emit(self, nodes, depth, out):
        for kind, title, value in nodes:
            if kind == "page":
                if value == "index.md" and depth == 0:
                    out.append(self.render_front_page(value))
                else:
                    out.append(self.render_page(value, shift=depth))
                continue
            children = value
            first = children[0] if children and children[0][0] == "page" else None
            merged = bool(first) and (self.first_h1(first[2]) or "").strip().lower() == title.strip().lower()
            gid = self.page_ids[first[2]] if merged else "g-" + slugify(title)
            out.append("%s %s {#%s}\n" % ("#" * (depth + 1), title, gid))
            if merged:
                # The first page repeats the group's title: use it as the chapter intro.
                out.append(self.render_page(first[2], shift=depth, drop_h1=True))
                children = children[1:]
            self.emit(children, depth + 1, out)

    def build(self):
        out = []
        self.emit(self.nodes, 0, out)
        return "\n".join(out)


# ------------------------------------------------------------------- pandoc
def find_engine(requested):
    if requested != "auto":
        return requested if shutil.which(requested) else None
    for name in ("xelatex", "typst", "lualatex"):
        if shutil.which(name):
            return name
    return None


def main():
    ap = argparse.ArgumentParser(description="Build the handbook PDF with pandoc.")
    ap.add_argument("--engine", default="auto", choices=["auto", "xelatex", "lualatex", "typst"])
    ap.add_argument("--output", default=str(HERE / "F4F4-handbook.pdf"))
    ap.add_argument("--paper", default="a4", help="a4 (default) or letter")
    ap.add_argument("--keep-md", action="store_true", help="save the combined Markdown to pdf/build/combined.md")
    args = ap.parse_args()

    if not shutil.which("pandoc"):
        sys.exit("ERROR: pandoc was not found on PATH. Install it from https://pandoc.org/installing.html")
    engine = find_engine(args.engine)
    if not engine:
        sys.exit("ERROR: no PDF engine found (%s). Install MiKTeX (xelatex) or typst - see pdf/README.md." % args.engine)

    config = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    docs_dir = ROOT / config.get("docs_dir", "docs")
    title = config.get("site_name", "Handbook")
    builder = Builder(docs_dir, parse_nav(config["nav"]))
    combined = builder.build()
    for w in builder.warnings:
        print("WARNING: " + w)

    with tempfile.TemporaryDirectory() as tmp:
        if args.keep_md:
            md_path = HERE / "build" / "combined.md"
            md_path.parent.mkdir(exist_ok=True)
        else:
            md_path = Path(tmp) / "combined.md"
        md_path.write_text(combined, encoding="utf-8")

        cmd = [
            "pandoc", str(md_path), "-f", "markdown", "-o", str(args.output),
            "--pdf-engine=" + engine,
            "--toc", "--toc-depth=2", "--number-sections",
            "--resource-path=" + str(docs_dir),
            "--metadata", "title=" + title,
            "--metadata", "date=" + datetime.date.today().strftime("%d %B %Y"),
            "-V", "papersize=" + args.paper,
            "-V", "fontsize=11pt",
        ]
        if engine != "typst":
            cmd += [
                "--top-level-division=chapter",
                "-V", "documentclass=book",
                "-V", "classoption=oneside",
                "-V", "geometry:margin=2.2cm",
                "-V", "colorlinks=true",
                "-V", "linkcolor=black",
                "-V", "toccolor=black",
                "-V", "urlcolor=blue",
                "-H", str(HERE / "header.tex"),
            ]
        print("Engine: %s | pages: %d | writing %s" % (engine, len(builder.pages), args.output))
        # cwd = docs_dir so image paths like Cockpit/img/x.jpg resolve.
        result = subprocess.run(cmd, cwd=str(docs_dir))
        if result.returncode != 0:
            sys.exit("ERROR: pandoc failed (exit code %d)." % result.returncode)
    print("Done: " + str(args.output))


if __name__ == "__main__":
    main()
