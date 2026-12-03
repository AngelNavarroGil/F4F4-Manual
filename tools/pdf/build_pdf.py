#!/usr/bin/env python3
"""Build a manual's PDF from its Markdown sources with pandoc.

Each manual is a folder manuals/<AIRCRAFT>/ with a mkdocs.yml and a content/ folder.
Reads the page order and chapter groups from that mkdocs.yml, combines the pages into one
temporary Markdown document (the source files are never modified), and runs pandoc.
The PDF is written to output/<AIRCRAFT>/.

Options live in tools/pdf/settings.yaml (shared by all manuals) and, optionally, in
manuals/<AIRCRAFT>/pdf-settings.yaml (only for that manual). Command-line options
override both.

Usage (from anywhere):
    python tools/pdf/build_pdf.py --manual F4F4
    python tools/pdf/build_pdf.py --manual F4F4 --strict    # fail instead of just warning
    python tools/pdf/build_pdf.py --manual F4F4 --keep-md   # also save the combined Markdown

Needs: Python 3 + PyYAML (installed with MkDocs), pandoc, and a PDF engine (xelatex from
MiKTeX/TeX Live, or typst). Optional: Pillow (pip install pillow) to shrink heavy images.
See tools/pdf/README.md.
"""
import argparse
import datetime
import os
import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

try:  # optional: only used to shrink very large images
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

HERE = Path(__file__).resolve().parent      # tools/pdf
ROOT = HERE.parent.parent                    # repository root
MANUALS = ROOT / "manuals"
OUTPUT = ROOT / "output"
MANUAL_SETTINGS = "pdf-settings.yaml"        # optional, inside manuals/<AIRCRAFT>/

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LINK_RE = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s#]+\.md)(#[^)\s]*)?\)")
IMAGE_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)(\{[^}]*\})?')
IMAGE_ONLY_RE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?\s*$")
INCH_RE = re.compile(r'(?<=\d)"(?!\w)')  # 46.5" -> a real inch mark (math double prime), not a curly quote
EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
TABLE_LINE_RE = re.compile(r"^\s*\|")
AUTHORS_RE = re.compile(r"\*\*Manual Written By:?\*\*:?\s*(.+)", re.IGNORECASE)

ENGINES = ("auto", "xelatex", "lualatex", "typst")

# Built-in defaults; tools/pdf/settings.yaml overrides them, then manuals/<AIRCRAFT>/pdf-settings.yaml,
# and the command line overrides all of them.
DEFAULTS = {
    "title": None,
    "output": "auto",
    "authors": "auto",
    "cover": {"image": "auto", "style": "banner", "show_revision": True},
    "engine": "auto",
    "paper": "a4",
    "font_size": "11pt",
    "margin": "2.2cm",
    "double_sided": False,
    "chapter_page_break": "auto",
    "fonts": {"body": "auto", "headings": "auto"},
    "accent_color": "1F3A5F",
    "numbered_headings": True,
    "toc_depth": 2,
    "tables": {"keep_together_max_rows": 30, "style": "shaded"},
    "images": {"chart_width": 70, "optimize": True, "heavy_threshold_kb": 600, "max_width_px": 2000, "jpeg_quality": 85},
    "strict": False,
}
SIZE_RE = re.compile(r"^\d+(\.\d+)?(pt|cm|mm|in)$")


def merge_settings(defaults, user, warnings, path=""):
    """Defaults overlaid with the user's values; unknown keys are reported."""
    user = user if isinstance(user, dict) else {}
    for key in user:
        if key not in defaults:
            warnings.append("settings.yaml: unknown setting '%s%s' (ignored)" % (path, key))
    merged = {}
    for key, default in defaults.items():
        value = user.get(key, default)
        if isinstance(default, dict):
            merged[key] = merge_settings(default, value, warnings, path + key + ".")
        else:
            merged[key] = value
    return merged


def validate_settings(s, warnings):
    """Replace invalid values by their defaults (with a warning)."""
    def bad(name, value, expected, container, key):
        warnings.append("settings.yaml: '%s' is %r but must be %s; using the default" % (name, value, expected))
        container[key] = DEFAULTS[key] if container is s else DEFAULTS[name.split(".")[0]][key]

    def check_int(container, key, name, lo, hi):
        v = container[key]
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            bad(name, v, "a whole number from %d to %d" % (lo, hi), container, key)

    def check_bool(container, key, name):
        if not isinstance(container[key], bool):
            bad(name, container[key], "true or false", container, key)

    if s["engine"] not in ENGINES:
        bad("engine", s["engine"], "one of: " + ", ".join(ENGINES), s, "engine")
    if str(s["paper"]).lower() not in ("a4", "letter"):
        bad("paper", s["paper"], "a4 or letter", s, "paper")
    s["paper"] = str(s["paper"]).lower()
    for key in ("font_size", "margin"):
        if not isinstance(s[key], str) or not SIZE_RE.match(s[key]):
            bad(key, s[key], "a size such as 11pt, 2.2cm, 25mm or 1in", s, key)
    for key in ("double_sided", "numbered_headings", "strict"):
        check_bool(s, key, key)
    check_int(s, "toc_depth", "toc_depth", 1, 4)
    check_int(s["tables"], "keep_together_max_rows", "tables.keep_together_max_rows", 0, 1000)
    check_int(s["images"], "chart_width", "images.chart_width", 20, 100)
    check_bool(s["images"], "optimize", "images.optimize")
    check_int(s["images"], "heavy_threshold_kb", "images.heavy_threshold_kb", 1, 100000)
    check_int(s["images"], "max_width_px", "images.max_width_px", 200, 20000)
    check_int(s["images"], "jpeg_quality", "images.jpeg_quality", 1, 100)
    check_bool(s["cover"], "show_revision", "cover.show_revision")
    if str(s["cover"]["style"]).lower() not in ("banner", "full_page"):
        bad("cover.style", s["cover"]["style"], "banner or full_page", s["cover"], "style")
    s["cover"]["style"] = str(s["cover"]["style"]).lower()
    if str(s["tables"]["style"]).lower() not in ("shaded", "plain"):
        bad("tables.style", s["tables"]["style"], "shaded or plain", s["tables"], "style")
    s["tables"]["style"] = str(s["tables"]["style"]).lower()
    if str(s["chapter_page_break"]).lower() not in ("auto", "true", "false"):
        bad("chapter_page_break", s["chapter_page_break"], "auto, true or false", s, "chapter_page_break")
    s["chapter_page_break"] = str(s["chapter_page_break"]).lower()
    if not re.match(r"^[0-9A-Fa-f]{6}$", str(s["accent_color"])):
        bad("accent_color", s["accent_color"], "six hex digits such as 1F3A5F", s, "accent_color")
    s["accent_color"] = str(s["accent_color"]).upper()
    for key in ("body", "headings"):
        if not isinstance(s["fonts"][key], str) or not s["fonts"][key].strip():
            bad("fonts." + key, s["fonts"][key], 'a font name, or "default"', s["fonts"], key)
    for key, name, container in (("output", "output", s), ("authors", "authors", s), ("image", "cover.image", s["cover"])):
        if not isinstance(container[key], str) or not container[key].strip():
            warnings.append("settings.yaml: '%s' must be text; using the default" % name)
            container[key] = DEFAULTS[key] if container is s else DEFAULTS["cover"][key]
    if s["title"] is not None and not isinstance(s["title"], str):
        warnings.append("settings.yaml: 'title' must be text or null; using the site name")
        s["title"] = None


# "auto" fonts: the nicer TeX Gyre fonts when this TeX installation has them, otherwise the
# Latin Modern fonts that every installation has (so the build never stops on a missing font).
AUTO_FONTS = {"body": ("TeX Gyre Pagella", "texgyrepagella-regular.otf"),
              "headings": ("TeX Gyre Heros", "texgyreheros-regular.otf")}


def tex_file_installed(filename):
    exe = shutil.which("kpsewhich")
    if not exe:
        return False
    try:
        result = subprocess.run([exe, filename], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(result.stdout.strip())


def resolve_fonts(settings):
    """Returns {"body": name or None, "headings": name or None}; None = Latin Modern."""
    chosen, missing = {}, []
    for key, (name, filename) in AUTO_FONTS.items():
        value = settings["fonts"][key].strip()
        if value.lower() == "auto":
            if tex_file_installed(filename):
                chosen[key] = name
            else:
                chosen[key] = None
                missing.append(name)
        elif value.lower() == "default":
            chosen[key] = None
        else:
            chosen[key] = value
    if missing:
        say("NOTE: Font(s) not found in this TeX installation: %s. Using Latin Modern instead. "
                     "For the intended look install them (MiKTeX: run 'mpm --install=tex-gyre' or use "
                     "the MiKTeX Console > Packages > tex-gyre) and build again." % ", ".join(missing))
    return chosen


def say(message, stream=None):
    """Print without crashing on consoles that cannot show some characters."""
    stream = stream or sys.stdout
    enc = getattr(stream, "encoding", None) or "utf-8"
    stream.write(message.encode(enc, "replace").decode(enc) + "\n")


def slugify(text):
    text = re.sub(r"\{[^}]*\}", "", text).strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_]+", "-", text).strip("-")


def page_id(path):
    return "p-" + slugify(path[:-3].replace("/", "-"))


def latex_escape(text):
    table = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
             "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
             "^": r"\textasciicircum{}"}
    return "".join(table.get(c, c) for c in text)


# ---------------------------------------------------------------- nav parsing
def parse_nav(items, notes):
    """mkdocs nav -> list of ('page', title, path) / ('group', title, children)."""
    nodes = []
    for item in items:
        if isinstance(item, str):
            item = {None: item}
        for title, value in item.items():
            if isinstance(value, str):
                if EXTERNAL_RE.match(value):
                    notes.append("nav entry '%s' is an external link; not part of the PDF" % (title or value))
                    continue
                nodes.append(("page", title, posixpath.normpath(value)))
            else:
                children = parse_nav(value, notes)
                if children:
                    nodes.append(("group", title, children))
    return nodes


def prune_missing(nodes, docs, warnings):
    kept = []
    for kind, title, value in nodes:
        if kind == "page":
            if (docs / value).is_file():
                kept.append((kind, title, value))
            else:
                warnings.append("nav lists %s but that file does not exist; skipped" % value)
        else:
            children = prune_missing(value, docs, warnings)
            if children:
                kept.append((kind, title, children))
    return kept


def all_pages(nodes):
    for kind, _title, value in nodes:
        if kind == "page":
            yield value
        else:
            yield from all_pages(value)


def keep_tables_together(lines, max_rows):
    """Ask LaTeX to start a short table on a fresh page instead of splitting it."""
    out, i, in_fence = [], 0, False
    while i < len(lines):
        line = lines[i]
        if FENCE_RE.match(line):
            in_fence = not in_fence
            out.append(line)
            i += 1
        elif not in_fence and TABLE_LINE_RE.match(line):
            j = i
            while j < len(lines) and TABLE_LINE_RE.match(lines[j]):
                j += 1
            rows = j - i - 1  # header + body rows, without the |---| separator line
            if rows <= max_rows:
                out += ["```{=latex}", "\\needspace{%d\\baselineskip}" % (rows + 4), "```", ""]
            out += lines[i:j]
            i = j
        else:
            out.append(line)
            i += 1
    return out


# ------------------------------------------------------------ page rendering
class Builder:
    def __init__(self, docs_dir, nodes, work_dir, settings, warnings, notes):
        self.docs = docs_dir
        self.nodes = nodes
        self.work = work_dir
        self.cfg = settings
        self.warnings = warnings
        self.notes = notes
        self.pages = list(all_pages(nodes))
        self.page_ids = {p: page_id(p) for p in self.pages}
        self.image_map = {}
        self.image_bytes = [0, 0]  # before, after
        self.cover_image = None
        self.defined_ids = set()
        self.h1_slug = {p: slugify(self.first_h1(p) or "") for p in self.pages}
        # Links such as other-page.md#heading need an explicit id on that heading.
        self.wanted = set()
        for p in self.pages:
            for m in LINK_RE.finditer(self.read(p)):
                if m.group(3):
                    target = self.resolve(p, m.group(2))
                    slug = slugify(m.group(3)[1:])
                    if slug != self.h1_slug.get(target):
                        self.wanted.add((target, slug))
        listed = set(self.pages)
        for p in sorted(self.docs.rglob("*.md")):
            rel = p.relative_to(self.docs).as_posix()
            if rel not in listed:
                self.warnings.append("%s is not in nav, so it is left out of the PDF" % rel)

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

    # -- images: copied into the work folder, heavy ones shrunk -------------
    def prepare_image(self, rel):
        if rel in self.image_map:
            return self.image_map[rel]
        src = self.docs / rel
        if not src.is_file():
            self.warnings.append("image not found: %s" % rel)
            self.image_map[rel] = rel
            return rel
        out_rel, size = rel, src.stat().st_size
        dest = self.work / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        done = False
        img_cfg = self.cfg["images"]
        if img_cfg["optimize"] and Image is not None and size > img_cfg["heavy_threshold_kb"] * 1024 \
                and src.suffix.lower() in (".png", ".jpg", ".jpeg"):
            try:
                with Image.open(src) as opened:
                    opened.load()
                    im = opened
                    max_px = img_cfg["max_width_px"]
                    if im.width > max_px:
                        resample = getattr(Image, "Resampling", Image).LANCZOS
                        im = im.resize((max_px, round(im.height * max_px / im.width)), resample)
                    has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                    if has_alpha and src.suffix.lower() == ".png":
                        im.save(dest, "PNG", optimize=True)
                    else:
                        if has_alpha:
                            rgba = im.convert("RGBA")
                            flat = Image.new("RGB", rgba.size, "white")
                            flat.paste(rgba, mask=rgba.split()[-1])
                            im = flat
                        out_rel = posixpath.splitext(rel)[0] + ".jpg"
                        dest = self.work / out_rel
                        im.convert("RGB").save(dest, "JPEG", quality=img_cfg["jpeg_quality"], optimize=True)
                    done = True
            except Exception as exc:  # fall back to the original file
                self.warnings.append("could not shrink %s (%s); using the original" % (rel, exc))
        if not done:
            shutil.copy2(src, dest)
        self.image_bytes[0] += size
        self.image_bytes[1] += dest.stat().st_size
        self.image_map[rel] = out_rel
        return out_rel

    def fix_inline(self, line, current):
        line = INCH_RE.sub("$''$", line)  # the text fonts have no inch sign; the math font does

        def link(m):
            target = self.resolve(current, m.group(2))
            if target not in self.page_ids:
                self.warnings.append("%s: link to unknown page %s" % (current, m.group(2)))
                return m.group(1)
            if m.group(3) and slugify(m.group(3)[1:]) != self.h1_slug.get(target):
                return "[%s](#%s-%s)" % (m.group(1), self.page_ids[target], slugify(m.group(3)[1:]))
            return "[%s](#%s)" % (m.group(1), self.page_ids[target])

        def image(m):
            alt, src, attrs = m.group(1), m.group(2), m.group(3) or ""
            if not re.match(r"^(https?:|/)", src):
                src = self.prepare_image(self.resolve(current, src))
            if alt:
                alt = alt[:1].upper() + alt[1:]  # the alt text becomes the figure caption
            # Pictures marked .wide (the cockpit photos) use the full text width. All others
            # (charts, ...) are shown at images.chart_width percent, unless a width is given.
            if ".wide" not in attrs and "width" not in attrs:
                attrs = "{width=%d%%}" % self.cfg["images"]["chart_width"]
            elif ".wide" in attrs and "width" not in attrs:
                attrs = ""
            return "![%s](%s)%s" % (alt, src, attrs)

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
            slug = slugify(text)
            if (rel, slug) in self.wanted:
                attr = " {#%s-%s}" % (self.page_ids[rel], slug)
                self.defined_ids.add((rel, slug))
            out.append("%s %s%s" % ("#" * min(6, level + shift), text, attr))
        max_rows = self.cfg["tables"]["keep_together_max_rows"]
        return "\n".join(keep_tables_together(out, max_rows)).strip() + "\n"

    def render_front_page(self, rel):
        """index.md: its picture becomes the cover, its disclaimer stays as 'About this Handbook'.
        Its own title and hand-written contents list are dropped (the PDF has a real contents page)."""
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
            if skipping:
                continue
            if (not in_fence and self.cover_image is None and self.cfg["cover"]["image"].strip().lower() == "auto"
                    and IMAGE_ONLY_RE.match(line)):
                fixed = self.fix_inline(line, rel)
                self.cover_image = IMAGE_RE.search(fixed).group(2)
                continue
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
        for target, slug in sorted(self.wanted - self.defined_ids):
            self.warnings.append("a link points to heading '#%s' in %s, but that heading does not exist"
                                 % (slug, target))
        return "\n".join(out)

    def authors(self):
        setting = self.cfg["authors"].strip()
        if setting.lower() == "none":
            return ""
        if setting.lower() != "auto":
            return setting
        for p in self.pages:
            m = AUTHORS_RE.search(self.read(p))
            if m:
                return m.group(1).strip()
        return ""


# --------------------------------------------------------------------- misc
def git_revision(manual_dir):
    git = shutil.which("git")
    if not git:
        return ""
    try:
        run = lambda *a: subprocess.run([git] + list(a), cwd=str(ROOT), capture_output=True,
                                        text=True, encoding="utf-8", errors="replace")
        rev = run("rev-parse", "--short", "HEAD").stdout.strip()
        if not rev:
            return ""
        # what changes the PDF: the manual's own files and the shared PDF look and settings
        paths = [manual_dir.relative_to(ROOT).as_posix(), "tools/pdf/header.tex",
                 "tools/pdf/tables.lua", "tools/pdf/settings.yaml"]
        dirty = run("status", "--porcelain", "--", *paths).stdout.strip()
        return rev + (" (uncommitted changes)" if dirty else "")
    except OSError:
        return ""


def find_engine(requested):
    if requested != "auto":
        return requested if shutil.which(requested) else None
    for name in ("xelatex", "typst", "lualatex"):
        if shutil.which(name):
            return name
    return None


def available_manuals():
    if not MANUALS.is_dir():
        return []
    return sorted(d.name for d in MANUALS.iterdir() if (d / "mkdocs.yml").is_file())


def pick_manual(requested):
    """Folder name of the manual to build (case-insensitive match), or exit with the list."""
    names = available_manuals()
    if not names:
        sys.exit("ERROR: no manuals found. Expected folders like manuals/F4F4/ with a mkdocs.yml inside.")
    if not requested:
        if len(names) == 1:
            return names[0]
        sys.exit("ERROR: say which manual to build with --manual (available: %s)." % ", ".join(names))
    for name in names:
        if name.lower() == requested.lower():
            return name
    sys.exit("ERROR: no manual called '%s' (available: %s)." % (requested, ", ".join(names)))


def load_yaml_dict(path, what):
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        sys.exit("ERROR: cannot read %s: %s" % (path, exc))
    if not isinstance(data, dict):
        sys.exit("ERROR: %s must contain lines like %s." % (path, what))
    return data


def overlay(base, extra):
    """base with extra's values on top (nested sections merged key by key)."""
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = overlay(out[key], value)
        else:
            out[key] = value
    return out


def load_mkdocs_config(path):
    """A manual's mkdocs.yml, with the file named by INHERIT (if any) underneath it."""
    class Loader(yaml.SafeLoader):  # accept MkDocs' !ENV and python tags without failing
        pass
    Loader.add_multi_constructor("", lambda loader, suffix, node: None)
    config = yaml.load(path.read_text(encoding="utf-8"), Loader=Loader) or {}
    parent = config.pop("INHERIT", None)
    if parent:
        parent_path = (path.parent / parent).resolve()
        if parent_path.is_file():
            config = overlay(load_mkdocs_config(parent_path), config)
    return config


def main():
    ap = argparse.ArgumentParser(
        description="Build a manual's PDF with pandoc. Defaults come from tools/pdf/settings.yaml and "
                    "manuals/<AIRCRAFT>/pdf-settings.yaml; the options below override them.")
    ap.add_argument("--manual", default=None,
                    help="which manual to build: a folder name in manuals/, e.g. F4F4 "
                         "(may be left out when there is only one manual)")
    ap.add_argument("--settings", default=str(HERE / "settings.yaml"),
                    help="shared settings file (default: tools/pdf/settings.yaml)")
    ap.add_argument("--engine", default=None, choices=list(ENGINES), help="PDF engine")
    ap.add_argument("--output", default=None, help="output PDF file")
    ap.add_argument("--paper", default=None, choices=["a4", "letter"], help="paper size")
    ap.add_argument("--strict", action="store_true", help="exit with an error if there are any warnings")
    ap.add_argument("--no-optimize-images", action="store_true", help="use images exactly as they are")
    ap.add_argument("--keep-md", action="store_true",
                    help="also save the combined Markdown as output/<AIRCRAFT>/combined.md")
    args = ap.parse_args()

    manual = pick_manual(args.manual)
    manual_dir = MANUALS / manual
    out_dir = OUTPUT / manual

    if not shutil.which("pandoc"):
        sys.exit("ERROR: pandoc was not found on PATH. Install it from https://pandoc.org/installing.html")

    # --- settings: built-in defaults < settings.yaml < command line
    warnings, notes = [], []
    settings_path = Path(args.settings)
    user = {}
    if settings_path.is_file():
        user = load_yaml_dict(settings_path, "'paper: a4'")
    elif args.settings != str(HERE / "settings.yaml"):
        sys.exit("ERROR: settings file not found: %s" % settings_path)
    else:
        notes.append("tools/pdf/settings.yaml not found; using the built-in defaults")
    manual_settings = manual_dir / MANUAL_SETTINGS
    if manual_settings.is_file():
        user = overlay(user, load_yaml_dict(manual_settings, "'paper: a4'"))
    S = merge_settings(DEFAULTS, user, warnings)
    validate_settings(S, warnings)
    if args.engine:
        S["engine"] = args.engine
    if args.paper:
        S["paper"] = args.paper
    if args.no_optimize_images:
        S["images"]["optimize"] = False
    strict = args.strict or S["strict"]

    engine = find_engine(S["engine"])
    if not engine:
        sys.exit("ERROR: no PDF engine found (%s). Install MiKTeX (xelatex) or typst - see tools/pdf/README.md." % S["engine"])

    config = load_mkdocs_config(manual_dir / "mkdocs.yml")
    docs_dir = (manual_dir / config.get("docs_dir", "docs")).resolve()
    if not docs_dir.is_dir():
        sys.exit("ERROR: the content folder of %s does not exist: %s" % (manual, docs_dir))
    if "nav" not in config:
        sys.exit("ERROR: manuals/%s/mkdocs.yml has no nav: list of pages." % manual)
    title = S["title"] or config.get("site_name", "Handbook")
    if args.output:
        output = Path(args.output).resolve()
    else:
        name = S["output"] if S["output"].lower() != "auto" else "%s-handbook.pdf" % manual
        configured = Path(name)
        output = (configured if configured.is_absolute() else out_dir / configured).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    say("Manual: %s (%s)" % (manual, title))

    build_dir = out_dir
    work = build_dir / "pdf-work"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        nodes = prune_missing(parse_nav(config["nav"], notes), docs_dir, warnings)
        if not nodes:
            sys.exit("ERROR: no pages found in the nav of manuals/%s/mkdocs.yml." % manual)
        if S["images"]["optimize"] and Image is None:
            notes.append("Pillow is not installed, so large images are used as they are "
                         "(the PDF will be bigger). Install it with: pip install pillow")
        builder = Builder(docs_dir, nodes, work, S, warnings, notes)
        combined = builder.build()

        cover_setting = S["cover"]["image"].strip()
        if cover_setting.lower() not in ("auto", "none"):
            rel = posixpath.normpath(cover_setting.replace("\\", "/"))
            if (docs_dir / rel).is_file():
                builder.cover_image = builder.prepare_image(rel)
            else:
                warnings.append("settings: cover image not found in the content folder: %s" % rel)

        md_path = work / "combined.md"
        md_path.write_text(combined, encoding="utf-8")
        if args.keep_md:
            shutil.copyfile(md_path, build_dir / "combined.md")

        for n in notes:
            say("NOTE: " + n)
        for w in warnings:
            say("WARNING: " + w)
        if strict and warnings:
            sys.exit("ERROR: %d warning(s) and strict mode is on; no PDF was built." % len(warnings))

        authors = builder.authors()
        revision = git_revision(manual_dir) if S["cover"]["show_revision"] else ""
        built = datetime.date.today().strftime("%d %B %Y")
        cmd = [
            "pandoc", str(md_path), "-f", "markdown", "-o", str(output),
            "--pdf-engine=" + engine,
            "--toc", "--toc-depth=%d" % S["toc_depth"],
            "--resource-path=" + str(work),
            "--metadata", "title=" + title,
            "--metadata", "date=" + built,
            "-V", "papersize=" + S["paper"],
            "-V", "fontsize=" + S["font_size"],
        ]
        if S["numbered_headings"]:
            cmd.append("--number-sections")
        if authors:
            cmd += ["--metadata", "author=" + authors]
        if engine != "typst":
            info = "Revision %s, built %s" % (revision, built) if revision else "Built %s" % built
            vars_lines = ["\\gdef\\hbrevision{%s}" % latex_escape(info)]
            vars_lines.append("\\gdef\\hbaccent{%s}" % S["accent_color"])
            vars_lines.append("\\gdef\\hbcoverstyle{%s}" % S["cover"]["style"].replace("_", ""))
            flow = {"true": False, "false": True, "auto": not S["double_sided"]}[S["chapter_page_break"]]
            mode = "flow" if flow else ("double" if S["double_sided"] else "page")
            vars_lines.append("\\gdef\\hbchaptermode{%s}" % mode)
            if builder.cover_image:
                # absolute path (forward slashes, quoted) so LaTeX finds it whatever the pandoc version
                vars_lines.append('\\gdef\\hbcover{"%s"}' % (work / builder.cover_image).as_posix())
            (work / "vars.tex").write_text("\n".join(vars_lines) + "\n", encoding="utf-8")
            sides = ["-V", "classoption=twoside", "-V", "classoption=openany"] if S["double_sided"] \
                else ["-V", "classoption=oneside"]
            cmd += [
                "--top-level-division=chapter",
                "-V", "documentclass=book",
            ] + sides + [
                "-V", "classoption=table",
                "-V", "geometry:margin=" + S["margin"],
                "-V", "colorlinks=true",
                "-V", "linkcolor=black",
                "-V", "toccolor=black",
                "-V", "urlcolor=blue",
                "-H", str(work / "vars.tex"),
                "-H", str(HERE / "header.tex"),
            ]
            fonts = resolve_fonts(S)
            for key, var in (("body", "mainfont"), ("headings", "sansfont")):
                if fonts[key]:
                    cmd += ["-V", "%s=%s" % (var, fonts[key])]
            if S["tables"]["style"] == "shaded":
                cmd += ["--lua-filter", str(HERE / "tables.lua")]
        say("Engine: %s | source pages: %d | writing %s" % (engine, len(builder.pages), output))
        if builder.image_bytes[0]:
            say("Images: %.1f MB -> %.1f MB" % (builder.image_bytes[0] / 1048576.0,
                                                 builder.image_bytes[1] / 1048576.0))
        # cwd = work folder: it holds the combined Markdown and copies of all images.
        result = subprocess.run(cmd, cwd=str(work), stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            say(result.stderr, sys.stderr)
            if "permission denied" in result.stderr.lower() or "being used by another process" in result.stderr.lower():
                sys.exit("ERROR: cannot write %s. If the PDF is open in a viewer, close it and run again "
                         "(Windows will not let a program overwrite an open file)." % output)
            sys.exit("ERROR: pandoc failed (exit code %d)." % result.returncode)
        pandoc_warnings = [ln for ln in result.stderr.splitlines() if "[WARNING]" in ln]
        for ln in pandoc_warnings:
            say(ln)
        if strict and pandoc_warnings:
            sys.exit("ERROR: pandoc reported warnings and strict mode is on (the PDF was still written).")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    say("Done: %s" % output)


if __name__ == "__main__":
    main()
