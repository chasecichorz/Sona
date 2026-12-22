#!/usr/bin/env python3
"""Make the Sona Manual HTML pages (website/manual/ or /etc/sona/manual) from README.txt.

    python3 website/make-manual.py [--offline] [--style FILE] README.txt OUTPUT_DIR

GitHub (.github/workflows/website.yml) and sonalinux.com (sona-site-build)
run this each time the website is built, and Nix builds the same pages with
--offline for every Sona desktop. The look is taken from how-sona-works.html
(its <style>), so the whole site matches.
"""

import argparse
import html
import os
import re
import textwrap

# Groups for the Sona Manual index page. Any section added to README.txt later
# that is not listed here automatically appears under "More topics".
GROUPS = [
    (
        "Getting started and installing",
        [
            "Download",
            "What you get",
            "Installing Sona",
            "Installing from Windows, without a USB stick",
            "Sona next to Windows",
            "If you hear nothing: more than one sound card",
            "Logging in",
        ],
    ),
    (
        "Screen readers, braille and getting help",
        [
            "Keys worth knowing",
            "Linda keys",
            "Braille displays",
            "Getting help when you are stuck: Sona Assist",
            "Getting help from a sighted helper",
        ],
    ),
    (
        "Using the desktop",
        [
            "The Sona Main Menu",
            "The Sona desktop",
            "Sona Kids",
            "Zoom meetings with Linda",
        ],
    ),
    (
        "AI helpers",
        [
            "The Claude Code Window",
            "The Codex Window",
            "The Antigravity Window",
            "The Gemini Window",
            "The GPT Window",
            "The Grok Window",
            "CodeRabbit in the terminal",
        ],
    ),
    (
        "Media, music, radio and games",
        [
            "Sona Media Center",
            "Sona Studio: making music from loops",
            "Mixing: buses, sends, sidechain, automation, export choices, autosave",
            "Clips, how loud, exports and templates (ideas from REAPER and OSARA)",
            "Radio shows with Virtual Cables",
            "Station: radio broadcasting",
            "SonoBus: playing music and talking together",
            "Windows audio games",
            "TeamTalk sound packs",
        ],
    ),
    (
        "Sona Manager, hardware and settings",
        [
            "Sona Manager: adding programs, updating, undoing",
            "Removing and putting back programs that come with Sona",
            "Android and virtual machines",
            "Services",
            "Faster Google Drive with your own Google key",
            "Backups and saving your setup",
            "Bluetooth, pairing and your phone",
            "Fingerprint reader",
            "Maker Tuning: your computer's own sound settings from its maker",
        ],
    ),
    (
        "Updating and how Sona works",
        [
            "Updating",
            "How Sona is put together",
            "Changing your system",
            "Trying a program without installing it",
            "Good to know",
            "How Sona works underneath",
            "Licence",
        ],
    ),
]

EXTRA_STYLE = """<style>
  .breadcrumb { margin: 0 0 0.6rem; font-size: 1rem; }
  .pager ul { list-style: none; padding-left: 0; }
  .pager li { margin: 0.4rem 0; }
  .filter-box label { display: block; font-weight: 700; margin-bottom: 0.3rem; }
  .filter-box input {
    width: 100%;
    max-width: 28rem;
    font: inherit;
    padding: 0.45rem 0.6rem;
    color: var(--fg);
    background: var(--bg);
    border: 2px solid var(--border);
    border-radius: 6px;
  }
  .filter-box input:focus { outline: 3px solid var(--link); outline-offset: 2px; }
  .filter-status { margin: 0.5rem 0 0; font-size: 1rem; }
</style>"""

FILTER_SCRIPT = """<script>
(function () {
  const box = document.getElementById("filter-box");
  const input = document.getElementById("manual-filter");
  const status = document.getElementById("filter-status");
  if (!box || !input || !status) return;
  box.hidden = false;
  const sections = Array.from(document.querySelectorAll("main section[data-group]"));
  const items = Array.from(document.querySelectorAll("main section[data-group] li"));
  const total = items.length;
  function update() {
    const q = input.value.trim().toLowerCase();
    const words = q ? q.split(/\\s+/) : [];
    let shown = 0;
    for (const li of items) {
      const hay = (li.dataset.search || li.textContent || "").toLowerCase();
      const match = words.every(w => hay.includes(w));
      li.hidden = !match;
      if (match) shown += 1;
    }
    for (const sec of sections) {
      const any = sec.querySelector("li:not([hidden])") !== null;
      sec.hidden = !any;
    }
    if (!q) {
      status.textContent = "Showing all " + total + " topics.";
    } else if (shown === 0) {
      status.textContent = "No topics match \\"" + input.value.trim() + "\\".";
    } else if (shown === 1) {
      status.textContent = "1 topic matches \\"" + input.value.trim() + "\\".";
    } else {
      status.textContent = shown + " of " + total + " topics match \\"" + input.value.trim() + "\\".";
    }
  }
  input.addEventListener("input", update);
  status.textContent = "Showing all " + total + " topics.";
})();
</script>"""


def slugify(text):
    cleaned = text.replace("'", "").replace("\u2019", "")
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned.lower()).strip("-")
    return slug or "section"


def parse_sections(text):
    """Return (intro_lines, [(title, body_lines), ...]) from README.txt."""
    lines = text.splitlines()
    intro = []
    sections = []
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if line.strip() and not line.startswith(" "):
            if re.fullmatch(r"={3,}", nxt.strip()):
                # Document title ("Sona")
                i += 2
                continue
            if re.fullmatch(r"-{3,}", nxt.strip()):
                sections.append((line.strip(), []))
                i += 2
                continue
        if sections:
            sections[-1][1].append(line)
        else:
            intro.append(line)
        i += 1
    return intro, sections


def _leading_spaces(line):
    return len(line) - len(line.lstrip(" "))


def _is_subheading(lines, i):
    """Single non-indented title line surrounded by blank lines."""
    line = lines[i]
    if not line.strip() or line.startswith((" ", "-", "*")):
        return False
    if re.match(r"^\d+\.\s+", line):
        return False
    prev_blank = i == 0 or not lines[i - 1].strip()
    next_blank = i + 1 >= len(lines) or not lines[i + 1].strip()
    if not (prev_blank and next_blank):
        return False
    s = line.strip()
    if len(s) > 95 or s.startswith("("):
        return False
    if s[-1] in ".:?!);":
        return False
    return True


def _next_nonblank(lines, i):
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


def _parse_list_item(lines, i, first_text, base_indent, is_ordered):
    """Parse one list item (bullet or numbered) and its continuations."""
    children = [("p", [first_text])]
    i += 1
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            j = _next_nonblank(lines, i)
            if j >= len(lines):
                i = j
                break
            nxt = lines[j]
            # Next sibling list item ends this item (the outer loop keeps the list going)
            if (not is_ordered and nxt.startswith("- ")) or (
                is_ordered and re.match(r"^\d+\.\s+", nxt)
            ):
                i = j
                break
            nxt_indent = _leading_spaces(nxt)
            if nxt_indent >= base_indent + 2 and not re.match(r"^\s+-\s+", nxt):
                # Indented code block inside this list item
                code_lines = []
                i = j
                while i < len(lines):
                    if not lines[i].strip():
                        k = _next_nonblank(lines, i)
                        if k < len(lines) and _leading_spaces(lines[k]) >= base_indent + 2:
                            code_lines.append("")
                            i += 1
                            continue
                        break
                    if _leading_spaces(lines[i]) >= base_indent + 2:
                        code_lines.append(lines[i])
                        i += 1
                    else:
                        break
                children.append(("pre", textwrap.dedent("\n".join(code_lines))))
                continue
            if nxt_indent >= base_indent:
                if re.match(r"^\s+-\s+", nxt):
                    # Nested sub-bullet after blank line
                    i = j
                    sub_match = re.match(r"^(\s+)-\s+(.*)$", lines[i])
                    sub_text = sub_match.group(2).strip()
                    if children and children[-1][0] == "ul":
                        children[-1][1].append([sub_text])
                    else:
                        children.append(("ul", [[sub_text]]))
                    i += 1
                    continue
                # Continuation paragraph inside this list item
                children.append(("p", [nxt.strip()]))
                i = j + 1
                continue
            # Unindented line after blank line ends this item (and the list)
            i = j
            break

        # Non-blank line immediately following
        if (not is_ordered and line.startswith("- ")) or (
            is_ordered and re.match(r"^\d+\.\s+", line)
        ):
            break
        sub_match = re.match(r"^(\s+)-\s+(.*)$", line)
        if sub_match and len(sub_match.group(1)) >= base_indent:
            sub_text = sub_match.group(2).strip()
            if children and children[-1][0] == "ul":
                children[-1][1].append([sub_text])
            else:
                children.append(("ul", [[sub_text]]))
            i += 1
            continue
        if _leading_spaces(line) >= base_indent:
            if children and children[-1][0] == "ul":
                children[-1][1][-1].append(line.strip())
            elif children and children[-1][0] == "p":
                children[-1][1].append(line.strip())
            else:
                children.append(("p", [line.strip()]))
            i += 1
            continue
        break

    # Normalize paragraph lists into strings
    norm = []
    for kind, val in children:
        if kind == "p":
            norm.append(("p", " ".join(val)))
        elif kind == "ul":
            norm.append(("ul", [" ".join(sub) for sub in val]))
        else:
            norm.append((kind, val))
    return norm, i


def parse_blocks(lines):
    """Parse section body lines into structured blocks."""
    blocks = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        # Subheading
        if _is_subheading(lines, i):
            blocks.append(("h2", line.strip()))
            i += 1
            continue

        # Unordered list
        if line.startswith("- "):
            items = []
            while i < n and lines[i].startswith("- "):
                item, i = _parse_list_item(lines, i, lines[i][2:].strip(), 2, False)
                items.append(item)
            blocks.append(("ul", items))
            continue

        # Ordered list
        m = re.match(r"^(\d+\.\s+)(.*)$", line)
        if m:
            items = []
            while i < n:
                m = re.match(r"^(\d+\.\s+)(.*)$", lines[i])
                if not m:
                    break
                item, i = _parse_list_item(lines, i, m.group(2).strip(), len(m.group(1)), True)
                items.append(item)
            blocks.append(("ol", items))
            continue

        # Indented code / command block
        if line.startswith("  "):
            code_lines = []
            while i < n:
                if not lines[i].strip():
                    k = _next_nonblank(lines, i)
                    if k < n and lines[k].startswith("  ") and not lines[k].startswith("- "):
                        code_lines.append("")
                        i += 1
                        continue
                    break
                if lines[i].startswith("  "):
                    code_lines.append(lines[i])
                    i += 1
                else:
                    break
            blocks.append(("pre", textwrap.dedent("\n".join(code_lines))))
            continue

        # Regular paragraph (or consecutive "Label: value" lines as a list)
        para = []
        while i < n:
            cur = lines[i]
            if not cur.strip():
                break
            if cur.startswith("- ") or re.match(r"^\d+\.\s+", cur) or cur.startswith("  "):
                break
            para.append(cur.strip())
            i += 1
        if len(para) >= 2 and all(re.match(r"^[A-Z][^:]{1,25}:\s+\S+$", p) for p in para):
            blocks.append(("ul", [[("p", p)] for p in para]))
        else:
            blocks.append(("p", " ".join(para)))
    return blocks


INLINE_RE = re.compile(
    r'(?P<url>https?://[^\s<>"\')]+)'
    r'|(?P<email>\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b)'
    r'|"(?P<quoted>[^"\n]{2,120})"'
)


def format_inline(text, title_to_slug, current_slug=None):
    """Escape HTML and link URLs, emails, and exact quoted section titles."""
    e = html.escape
    parts = []
    pos = 0
    for m in INLINE_RE.finditer(text):
        parts.append(e(text[pos : m.start()]))
        if m.group("url"):
            raw = m.group("url")
            tail = ""
            while raw and raw[-1] in ".,;:!?)":
                tail = raw[-1] + tail
                raw = raw[:-1]
            parts.append(f'<a href="{e(raw, quote=True)}">{e(raw)}</a>{e(tail)}')
        elif m.group("email"):
            addr = m.group("email")
            parts.append(f'<a href="mailto:{e(addr, quote=True)}">{e(addr)}</a>')
        elif m.group("quoted"):
            q = m.group("quoted")
            target = title_to_slug.get(q.lower())
            if target and target != current_slug:
                parts.append(f'&ldquo;<a href="{e(target, quote=True)}.html">{e(q)}</a>&rdquo;')
            else:
                parts.append(e(f'"{q}"'))
        pos = m.end()
    parts.append(e(text[pos:]))
    return "".join(parts)


def render_blocks(blocks, title_to_slug, current_slug=None):
    """Render parsed blocks to HTML and return (html_lines, [(id, h2_title), ...])."""
    e = html.escape
    out = []
    headings = []
    used_ids = set()

    def unique_id(text):
        base = slugify(text)
        cid = base
        k = 2
        while cid in used_ids:
            cid = f"{base}-{k}"
            k += 1
        used_ids.add(cid)
        return cid

    for kind, val in blocks:
        if kind == "h2":
            hid = unique_id(val)
            headings.append((hid, val))
            out.append(f'<h2 id="{hid}">{e(val)}</h2>')
        elif kind == "p":
            out.append(f"<p>{format_inline(val, title_to_slug, current_slug)}</p>")
        elif kind == "pre":
            out.append(f"<pre><code>{e(val)}</code></pre>")
        elif kind in ("ul", "ol"):
            out.append(f"<{kind}>")
            for item in val:
                if len(item) == 1 and item[0][0] == "p":
                    out.append(f"<li>{format_inline(item[0][1], title_to_slug, current_slug)}</li>")
                else:
                    parts = []
                    for idx, (ckind, cval) in enumerate(item):
                        if ckind == "p":
                            formatted = format_inline(cval, title_to_slug, current_slug)
                            if idx == 0 and len(item) > 1 and all(k != "p" for k, _ in item[1:]):
                                parts.append(formatted)
                            else:
                                parts.append(f"<p>{formatted}</p>")
                        elif ckind == "pre":
                            parts.append(f"<pre><code>{e(cval)}</code></pre>")
                        elif ckind == "ul":
                            subs = "".join(
                                f"<li>{format_inline(s, title_to_slug, current_slug)}</li>"
                                for s in cval
                            )
                            parts.append(f"<ul>{subs}</ul>")
                    out.append(f"<li>{''.join(parts)}</li>")
            out.append(f"</{kind}>")
    return out, headings


def assign_groups(sections):
    """Group sections in index order. Returns [(group_name, [section_dicts]), ...]."""
    by_lower = {}
    used_slugs = set()
    all_items = []
    for title, body_lines in sections:
        base = slugify(title)
        slug = base
        k = 2
        while slug in used_slugs:
            slug = f"{base}-{k}"
            k += 1
        used_slugs.add(slug)
        blocks = parse_blocks(body_lines)
        subheadings = [val for kind, val in blocks if kind == "h2"]
        item = {
            "title": title,
            "slug": slug,
            "blocks": blocks,
            "subheadings": subheadings,
            "group": None,
        }
        all_items.append(item)
        by_lower.setdefault(title.lower(), []).append(item)

    grouped = []
    placed = set()
    for group_name, wanted in GROUPS:
        entries = []
        for name in wanted:
            matches = by_lower.get(name.lower(), [])
            for item in matches:
                if item["slug"] not in placed:
                    item["group"] = group_name
                    entries.append(item)
                    placed.add(item["slug"])
        if entries:
            grouped.append((group_name, entries))

    leftovers = []
    for item in all_items:
        if item["slug"] not in placed:
            item["group"] = "More topics"
            leftovers.append(item)
    if leftovers:
        grouped.append(("More topics", leftovers))
    return grouped


def render_index(intro_blocks, grouped, title_to_slug, style, offline=False):
    e = html.escape
    intro_html, _ = render_blocks(intro_blocks, title_to_slug)
    out = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Sona Manual</title>",
        style,
        EXTRA_STYLE,
        "</head>",
        "<body>",
        '<a href="#main" class="skip">Skip to the table of contents</a>',
        "<header>",
    ]
    if not offline:
        out.append('<p class="breadcrumb"><a href="../index.html">Back to the Sona home page</a></p>')
    out.append("<h1>Sona Manual</h1>")
    if offline:
        out.append(
            '<p class="tagline">The full Sona guide, split into one page per topic, '
            "stored on this computer for offline reading.</p>"
        )
    else:
        out.append(
            '<p class="tagline">The full Sona guide, split into one page per topic. '
            'The same manual is on every Sona desktop as "Sona Manual".</p>'
        )
    out.extend(["</header>", '<main id="main">'])
    out.extend(intro_html)
    out.append(
        '<div id="filter-box" class="panel filter-box" hidden>'
        '<label for="manual-filter">Filter topics</label>'
        '<input id="manual-filter" type="search" autocomplete="off" '
        'placeholder="Type a word such as braille, studio, wifi, or sound">'
        '<p id="filter-status" class="filter-status" aria-live="polite"></p>'
        "</div>"
    )
    out.append('<nav aria-label="Manual sections"><p>Jump to a section:</p><ul>')
    for group_name, _ in grouped:
        gid = f"group-{slugify(group_name)}"
        out.append(f'<li><a href="#{gid}">{e(group_name)}</a></li>')
    out.append("</ul></nav>")

    for group_name, entries in grouped:
        gid = f"group-{slugify(group_name)}"
        out.append(f'<section data-group="{e(group_name, quote=True)}" aria-labelledby="{gid}">')
        out.append(f'<h2 id="{gid}">{e(group_name)}</h2>')
        out.append("<ul>")
        for item in entries:
            search_terms = " ".join([item["title"], group_name] + item["subheadings"])
            out.append(
                f'<li data-search="{e(search_terms, quote=True)}">'
                f'<a href="{e(item["slug"], quote=True)}.html">{e(item["title"])}</a></li>'
            )
        out.append("</ul></section>")

    out.append("</main>")
    out.append("<footer>")
    if offline:
        out.append(
            '<p>Online copy and downloads: '
            '<a href="https://sonalinux.com/manual/">sonalinux.com/manual</a>.</p>'
        )
    else:
        out.append(
            '<p>Also on this site: <a href="../whats-new.html">What\'s new in Sona</a>, '
            '<a href="../how-sona-works.html">How Sona works underneath</a>, and '
            '<a href="../index.html">the Sona home page</a>.</p>'
        )
    out.extend(
        [
            "</footer>",
            FILTER_SCRIPT,
            "</body>",
            "</html>",
            "",
        ]
    )
    return "\n".join(out)


def render_topic(item, prev_item, next_item, title_to_slug, style, offline=False):
    e = html.escape
    body_html, headings = render_blocks(item["blocks"], title_to_slug, current_slug=item["slug"])
    if offline:
        breadcrumb = (
            '<nav aria-label="Breadcrumb"><p class="breadcrumb">'
            '<a href="index.html">Sona Manual</a></p></nav>'
        )
    else:
        breadcrumb = (
            '<nav aria-label="Breadcrumb"><p class="breadcrumb">'
            '<a href="../index.html">Sona home</a> / '
            '<a href="index.html">Sona Manual</a></p></nav>'
        )
    out = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(item['title'])} — Sona Manual</title>",
        style,
        EXTRA_STYLE,
        "</head>",
        "<body>",
        '<a href="#main" class="skip">Skip to the topic</a>',
        "<header>",
        breadcrumb,
        f"<h1>{e(item['title'])}</h1>",
        f'<p class="tagline">Part of the <a href="index.html">Sona Manual</a> ({e(item["group"])}).</p>',
        "</header>",
        '<main id="main">',
    ]
    if len(headings) >= 2:
        out.append('<nav aria-label="On this page" class="panel"><p>On this page:</p><ul>')
        for hid, htitle in headings:
            out.append(f'<li><a href="#{hid}">{e(htitle)}</a></li>')
        out.append("</ul></nav>")
    out.extend(body_html)
    out.append("</main>")
    out.append("<footer>")
    out.append('<nav aria-label="Topic navigation" class="pager"><ul>')
    if prev_item is not None:
        out.append(
            f'<li>Previous topic: <a href="{e(prev_item["slug"], quote=True)}.html">'
            f'{e(prev_item["title"])}</a></li>'
        )
    out.append('<li><a href="index.html">All topics in the Sona Manual</a></li>')
    if next_item is not None:
        out.append(
            f'<li>Next topic: <a href="{e(next_item["slug"], quote=True)}.html">'
            f'{e(next_item["title"])}</a></li>'
        )
    out.append("</ul></nav>")
    out.append("</footer>")
    out.extend(["</body>", "</html>", ""])
    return "\n".join(out)


def build_manual(src_path, dest_dir, style, offline=False):
    with open(src_path, encoding="utf-8") as f:
        text = f.read()
    intro_lines, sections = parse_sections(text)
    intro_blocks = parse_blocks(intro_lines)
    grouped = assign_groups(sections)
    ordered = [item for _, entries in grouped for item in entries]
    title_to_slug = {item["title"].lower(): item["slug"] for item in ordered}

    os.makedirs(dest_dir, exist_ok=True)
    # Remove any stale HTML pages from previous builds
    for name in os.listdir(dest_dir):
        if name.endswith(".html"):
            os.remove(os.path.join(dest_dir, name))

    index_html = render_index(intro_blocks, grouped, title_to_slug, style, offline=offline)
    with open(os.path.join(dest_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    for idx, item in enumerate(ordered):
        prev_item = ordered[idx - 1] if idx > 0 else None
        next_item = ordered[idx + 1] if idx + 1 < len(ordered) else None
        page_html = render_topic(item, prev_item, next_item, title_to_slug, style, offline=offline)
        with open(os.path.join(dest_dir, f"{item['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(page_html)

    return ordered


def load_style(style_path=None):
    if style_path is None:
        here = os.path.dirname(os.path.abspath(__file__))
        style_path = os.path.join(here, "how-sona-works.html")
    with open(style_path, encoding="utf-8") as f:
        page = f.read()
    return page[page.index("<style>") : page.index("</style>") + len("</style>")]


def main():
    parser = argparse.ArgumentParser(description="Build Sona Manual HTML pages from README.txt.")
    parser.add_argument("--offline", action="store_true", help="Build self-contained offline pages")
    parser.add_argument("--style", help="HTML file to copy <style> from (default: how-sona-works.html)")
    parser.add_argument("src", help="Path to README.txt")
    parser.add_argument("dest", help="Output directory for HTML files")
    args = parser.parse_args()
    style = load_style(args.style)
    build_manual(args.src, args.dest, style, offline=args.offline)


if __name__ == "__main__":
    main()
