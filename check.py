"""Check the published links, disclosure, files and discovery metadata."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

from build import HERE, ORIGIN, files, sums, require

ROOT = HERE / "build"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.ids = set()
        self.canonicals = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        for field in ("href", "src"):
            if attrs.get(field):
                self.links.add(attrs[field])


def check():
    tree = files(ROOT)
    require(tree.pop("SHA256SUMS") == sums(tree), "Site integrity check failed")
    home = tree["index.html"].decode()
    require("Coming soon" not in home and 'id="papers"' in home, "Missing catalog")
    paths = {""}
    for edition in json.loads((HERE / "papers.json").read_text()):
        slug = edition["slug"]
        root = ROOT / slug
        payload = files(root)
        require(payload.pop("SHA256SUMS") == sums(payload), f"File mismatch in {slug}")
        record = json.loads(payload["verification/verification-record.json"])
        require(f'href="{slug}/"' in home and record["paper"]["title"] in home, "Unlisted paper")
        for doi in edition.get("published_dois", []):
            url = "https://doi.org/" + doi
            require(f'href="{url}"' in payload["index.html"].decode() and
                    all(f"[{doi}]({url})" in guide.decode()
                        for guide in (payload["llms.txt"], tree["llms.txt"])),
                    f"Missing public citation link for {doi}")
        require("No public Actions receipt" not in payload["verification/index.html"].decode(),
                "Incomplete verification page")
        paths.update(slug + "/" + name for name in
                     ("", "reading.pdf", "verification/", f"{edition['version']}/reader/"))
    sitemap = ElementTree.parse(ROOT / "sitemap.xml")
    require({item.text for item in sitemap.findall(".//{*}loc")} == {ORIGIN+p for p in paths}, "Sitemap mismatch")
    pages = {}
    for name, content in tree.items():
        if not name.endswith("index.html"):
            continue
        page = pages[name] = Links()
        page.feed(content.decode())
        page.close()
        require(page.canonicals == [ORIGIN + name.removesuffix("index.html")], f"Canonical URL for {name}")
    for name, page in pages.items():
        for href in sorted(page.links):
            url = urlsplit(urljoin(ORIGIN + name, href))
            if url.scheme == "mailto":
                continue
            require(url.scheme == "https", f"Unsupported URL in {name} {href}")
            if url.netloc != urlsplit(ORIGIN).netloc:
                continue
            target = unquote(url.path.lstrip("/"))
            if not target or target.endswith("/"):
                target += "index.html"
            require(target in tree, f"Broken link in {name} to {href}")
            anchor = unquote(url.fragment)
            if target in pages and anchor and not anchor.startswith("lean-"):
                require(anchor in pages[target].ids, f"Missing destination {name} to {href}")
    print(f"Checked {len(pages)} pages, {len(tree)} files and {sum(len(p.links) for p in pages.values())} links")


if __name__ == "__main__":
    check()
