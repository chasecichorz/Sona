#!/usr/bin/env python3
"""Check website/make-manual.py against README.txt and synthetic edge cases."""

from collections import Counter
from html.parser import HTMLParser
import os
import re
import subprocess
import sys
import tempfile


class PageInspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.ids = set()
        self.hrefs = []
        self.in_main = False
        self.skip_nav = 0
        self.main_chunks = []
        self.h1_count = 0
        self.ol_count = 0

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        self.tags.append(tag)
        if "id" in attr_map:
            self.ids.add(attr_map["id"])
        if tag == "a" and "href" in attr_map:
            self.hrefs.append(attr_map["href"])
        if tag == "h1":
            self.h1_count += 1
        if tag == "ol":
            self.ol_count += 1
        if tag == "main":
            self.in_main = True
        elif self.in_main and tag == "nav":
            self.skip_nav += 1
        elif self.in_main and not self.skip_nav and tag in ("p", "li", "h2", "pre", "br"):
            self.main_chunks.append(" ")

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        elif self.in_main and tag == "nav" and self.skip_nav:
            self.skip_nav -= 1

    def handle_data(self, data):
        if self.in_main and not self.skip_nav:
            self.main_chunks.append(data)


def extract_words(text):
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return re.findall(r"[A-Za-z0-9_/@:.-]+", text)


def readme_sections_and_words(readme_text):
    lines = readme_text.splitlines()
    section_titles = []
    words = []
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if line.strip() and not line.startswith(" ") and re.fullmatch(r"[=-]{3,}", nxt.strip()):
            if nxt.strip().startswith("-"):
                section_titles.append(line.strip())
            i += 2
            continue
        s = line.strip()
        if s.startswith("- "):
            s = s[2:]
        else:
            s = re.sub(r"^\d+\.\s+", "", s)
        words.extend(extract_words(s))
        i += 1
    return section_titles, words


def test_real_readme(repo):
    script = os.path.join(repo, "website", "make-manual.py")
    readme = os.path.join(repo, "README.txt")
    index_home = os.path.join(repo, "website", "index.html")

    with open(index_home, encoding="utf-8") as f:
        home_html = f.read()
    assert 'href="manual/"' in home_html, "website/index.html does not link to manual/"

    with open(readme, encoding="utf-8") as f:
        readme_text = f.read()
    section_titles, src_words = readme_sections_and_words(readme_text)
    assert len(section_titles) >= 40, f"Unexpectedly few README sections: {len(section_titles)}"

    with tempfile.TemporaryDirectory() as tmp:
        # Plant a stale file to verify cleanup on rebuild
        stale = os.path.join(tmp, "old-removed-page.html")
        with open(stale, "w", encoding="utf-8") as f:
            f.write("stale")

        subprocess.run([sys.executable, "-I", script, readme, tmp], check=True)

        assert not os.path.exists(stale), "Stale HTML file was not removed"
        files = sorted(f for f in os.listdir(tmp) if f.endswith(".html"))
        assert "index.html" in files, "manual/index.html missing"
        topic_files = [f for f in files if f != "index.html"]
        assert len(topic_files) == len(section_titles), (
            f"Expected {len(section_titles)} topic files, got {len(topic_files)}"
        )

        # Inspect every generated HTML file
        inspected = {}
        for fn in files:
            with open(os.path.join(tmp, fn), encoding="utf-8") as f:
                raw = f.read()
            p = PageInspector()
            p.feed(raw)
            inspected[fn] = (raw, p)
            assert 'lang="en"' in raw, f"{fn}: missing lang=en"
            assert p.h1_count == 1, f"{fn}: expected 1 h1, got {p.h1_count}"
            assert "main" in p.ids, f"{fn}: missing id=main"
            assert "#main" in p.hrefs, f"{fn}: missing skip link to #main"
            assert "header" in p.tags and "footer" in p.tags, f"{fn}: missing header/footer"
            if fn != "index.html":
                assert "index.html" in p.hrefs, f"{fn}: missing link back to index.html"
                assert "../index.html" in p.hrefs, f"{fn}: missing breadcrumb to ../index.html"

        # Every topic page must be linked from manual/index.html
        idx_raw, idx_p = inspected["index.html"]
        idx_links = set(idx_p.hrefs)
        for tf in topic_files:
            assert tf in idx_links, f"index.html does not link to {tf}"

        # Every internal link and anchor across all pages must resolve
        for fn, (_, p) in inspected.items():
            for href in p.hrefs:
                if href.startswith(("http://", "https://", "mailto:")):
                    continue
                if href.startswith("../"):
                    target = os.path.normpath(os.path.join(repo, "website", "manual", href))
                    if target.endswith("whats-new.html"):
                        continue
                    assert os.path.exists(target), f"{fn}: broken parent link {href}"
                    continue
                if href.startswith("#"):
                    assert href[1:] in p.ids, f"{fn}: broken anchor {href}"
                    continue
                assert href in inspected, f"{fn}: broken local link {href}"

        # Zero lost or extra words across the entire README
        dst_words = []
        for tf in topic_files:
            dst_words.extend(extract_words("".join(inspected[tf][1].main_chunks)))
        intro_match = re.search(r'<main id="main">(.*?)<div id="filter-box"', idx_raw, re.S)
        assert intro_match, "Could not locate intro block in index.html"
        intro_p = PageInspector()
        intro_p.in_main = True
        intro_p.feed(intro_match.group(1))
        dst_words.extend(extract_words("".join(intro_p.main_chunks)))

        cs, cd = Counter(src_words), Counter(dst_words)
        assert not (cs - cd), f"Missing words in manual HTML: {dict(cs - cd)}"
        assert not (cd - cs), f"Extra words in manual HTML: {dict(cd - cs)}"

        # Spot-check tricky real pages
        dl_raw = inspected["download.html"][0]
        assert "<ul>" in dl_raw and 'href="mailto:support@sonalinux.com"' in dl_raw
        assert 'href="installing-sona.html"' in dl_raw

        desk_raw = inspected["the-sona-desktop.html"][0]
        assert "<pre><code># Text editor\nctrl + alt + j\n    pluma</code></pre>" in desk_raw

        gd_p = inspected["faster-google-drive-with-your-own-google-key.html"][1]
        assert gd_p.ol_count == 1, f"Google Drive steps split into {gd_p.ol_count} lists"

        clips_raw = inspected["clips-how-loud-exports-and-templates-ideas-from-reaper-and-osara.html"][0]
        assert 'aria-label="On this page"' in clips_raw


def test_offline_mode(repo):
    script = os.path.join(repo, "website", "make-manual.py")
    style = os.path.join(repo, "website", "how-sona-works.html")
    readme = os.path.join(repo, "README.txt")

    with open(os.path.join(repo, "sona-home.nix"), encoding="utf-8") as f:
        home_nix = f.read()
    assert 'Desktop/Sona Manual.desktop' in home_nix, "sona-home.nix missing Desktop/Sona Manual.desktop"
    assert 'Desktop/Sona README.txt' not in home_nix, "sona-home.nix still installs Sona README.txt"

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [sys.executable, "-I", script, "--offline", "--style", style, readme, tmp],
            check=True,
        )
        files = sorted(f for f in os.listdir(tmp) if f.endswith(".html"))
        assert "index.html" in files and len(files) >= 41
        for fn in files:
            with open(os.path.join(tmp, fn), encoding="utf-8") as f:
                raw = f.read()
            p = PageInspector()
            p.feed(raw)
            for href in p.hrefs:
                assert not href.startswith("../"), f"Offline page {fn} has broken parent link {href}"
                if href.startswith(("http://", "https://", "mailto:")):
                    continue
                if href.startswith("#"):
                    assert href[1:] in p.ids, f"Offline page {fn} has broken anchor {href}"
                else:
                    assert href in files, f"Offline page {fn} has broken local link {href}"


def test_synthetic_edge_cases(repo):
    script = os.path.join(repo, "website", "make-manual.py")
    sample = """\
Sona
====

Intro paragraph with <tag> & "quotes".

Brand New Topic
---------------

Visit https://example.com/docs. Or mail test@example.com!

1. First step.

   Continuation of first step.

2. Second step:

       echo "<hi> & bye"

Custom Subheading

- Bullet one with "Second New Topic" reference.

      code --flag

  After code inside bullet one.

Second New Topic
----------------

Plain text here.
"""
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "README.txt")
        out = os.path.join(tmp, "out")
        with open(src, "w", encoding="utf-8") as f:
            f.write(sample)
        subprocess.run([sys.executable, "-I", script, src, out], check=True)

        with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
            idx = f.read()
        assert "More topics" in idx
        assert "&lt;tag&gt; &amp; &quot;quotes&quot;" in idx
        assert 'href="brand-new-topic.html"' in idx
        assert 'href="second-new-topic.html"' in idx

        with open(os.path.join(out, "brand-new-topic.html"), encoding="utf-8") as f:
            page = f.read()
        assert '<a href="https://example.com/docs">https://example.com/docs</a>.' in page
        assert '<a href="mailto:test@example.com">test@example.com</a>!' in page
        assert 'echo &quot;&lt;hi&gt; &amp; bye&quot;' in page
        assert '<h2 id="custom-subheading">Custom Subheading</h2>' in page
        assert '<a href="second-new-topic.html">Second New Topic</a>' in page
        assert "<pre><code>code --flag</code></pre><p>After code inside bullet one.</p>" in page


def main():
    repo = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    test_real_readme(repo)
    test_offline_mode(repo)
    test_synthetic_edge_cases(repo)
    print("Sona Manual check passed.")


if __name__ == "__main__":
    main()
