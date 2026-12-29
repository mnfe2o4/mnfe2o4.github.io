"""Check links against the exact publish list, including nested error URLs."""
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote
import re

from tools.common import ROOT
from tools.check_travel_data import require


class References(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            require(a["id"] not in self.ids, f"Duplicate anchor {a['id']}")
            self.ids.add(a["id"])
        self.links.extend(a[name] for name in ("src", "href", "poster") if a.get(name))
        if a.get("srcset"):
            self.links.extend(src.strip().split()[0] for src in a["srcset"].split(","))
        if tag == "img":
            require("alt" in a, f"Missing alt for {a.get('src')}")


def check_links(outputs, static):
    names = set(outputs) | set(static)
    pages = {name: References(text) for name, text in outputs.items() if name.endswith(".html")}
    edges = defaultdict(set)
    count = 0

    def verify(name, value, base=None):
        nonlocal count
        url = urlsplit(urljoin("/" + (base or name), value))
        if url.scheme or url.netloc:
            require(url.scheme in ("https", "http", "mailto", "data"), f"{name}: invalid URL")
            return
        target = unquote(url.path).lstrip("/")
        if target.endswith("/") or not target:
            target += "index.html"
        if base and target == base:
            target = name
        require(target in names, f"{name}: missing published target {value} ({target})")
        if target in pages:
            edges[name].add(target)
            if url.fragment:
                require(unquote(url.fragment) in pages[target].ids, f"{name}: missing anchor {value}")
        count += 1

    for name, page in pages.items():
        for value in page.links:
            verify(name, value)
            if name == "404.html":
                verify(name, value, "articles/nested/unknown.html")
    for name in static:
        if name.endswith(".css"):
            text = (ROOT / name).read_text("utf8")
            for url in re.findall(r"""(?:url\(\s*|@import\s+(?!url\())["']?([^'"()\s;]+)""", text):
                if not url.startswith(("data:", "#")):
                    verify(name, url)
    reachable = {"index.html", "404.html"}
    stack = ["index.html"]
    while stack:
        for dest in edges[stack.pop()] - reachable:
            reachable.add(dest)
            stack.append(dest)
    require(reachable == pages.keys(), f"Unreachable pages: {pages.keys() - reachable}")
    return len(pages), count


def check_webp(path):
    # EXIF and XMP are top-level RIFF chunks. Skip pixel data without decoding it.
    with path.open("rb") as f:
        header = f.read(12)
        size = path.stat().st_size
        require(header[:4] == b"RIFF" and header[8:] == b"WEBP"
                and int.from_bytes(header[4:8], "little") + 8 == size, f"Malformed {path}")
        seen = False
        while f.tell() < size:
            chunk = f.read(8)
            require(len(chunk) == 8 and chunk[:4] not in (b"EXIF", b"XMP "), f"Metadata in {path}")
            seen |= chunk[:4] in (b"VP8 ", b"VP8L")
            length = int.from_bytes(chunk[4:], "little")
            f.seek(length + (length % 2), 1)
        require(f.tell() == size and seen, f"Invalid WebP {path}")
