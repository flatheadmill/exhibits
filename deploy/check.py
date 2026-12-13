"""Check publication boundaries without a build tool or a metadata registry."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
HOST = "exhibits.k8s.orb.local"
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
LABELS = {"question", "moment", "omissions"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class Index(HTMLParser):
    """Look for authored text, not a particular heading, element or layout."""

    def __init__(self, root):
        super().__init__()
        self.links = []
        self.fields = {}
        self.current = None
        path = root / "index.html"
        if not path.is_file():
            raise ValueError(f"Missing {path}")
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
        field = attrs.get("data-label")
        if field in LABELS:
            if self.current or field in self.fields:
                raise ValueError(f"Nested or repeated label: {field}")
            if tag in VOID:
                if tag != "img":
                    raise ValueError(f"Put the {field} label on text or an image with alt text")
                self.fields[field] = attrs.get("alt") or ""
                return
            self.current = (tag, field)
            self.fields[field] = ""

    def handle_data(self, data):
        if self.current:
            self.fields[self.current[1]] += data

    def handle_endtag(self, tag):
        if self.current and tag == self.current[0]:
            self.current = None


def check(root=ROOT):
    catalogue, rooms = root / "catalogue", root / "rooms"
    for tree in (catalogue, rooms):
        for path in [tree, *tree.rglob("*")]:
            name = path.name.lower()
            if (path.is_symlink() or not (path.is_dir() or path.is_file())
                    or name.startswith((".", "test_")) or name in {"node_modules", "__pycache__", "dockerfile"}
                    or name.endswith((".log", ".sh", ".py", ".md", ".bak", ".map", "~"))):
                raise ValueError(f"Not a visitor file: {path}")

    sites = {HOST: catalogue}
    for room in sorted(rooms.iterdir()):
        if not room.is_dir() or not SLUG.fullmatch(room.name):
            raise ValueError(f"Expected a single DNS label directory: {room}")
        index = Index(room)
        for name in LABELS:
            if not index.fields.get(name, "").strip():
                raise ValueError(f"Missing or empty {name} label in {room}")
        sites[f"{room.name}.{HOST}"] = room

    links = Counter(link for link in Index(catalogue).links
                    if (urlsplit(link).hostname or "").endswith("." + HOST))
    expected = Counter(f"https://{host}/" for host in sites if host != HOST)
    if links != expected:
        raise ValueError(f"Catalogue links: missing {expected - links}, extra {links - expected}")
    print(f"Checked catalogue and {len(sites) - 1} exhibit(s).", flush=True)
    return sites


if __name__ == "__main__":
    check()
