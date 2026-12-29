"""Check the homepage, its local links and the file inventory."""
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).parent / "site"
URL = "https://research.ajsuarez.com/"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                assert value not in self.ids, value
                self.ids.add(value)
            if name in {"href", "src"}:
                self.links.append(value)


def check():
    manifest = ROOT / "SHA256SUMS"
    entries = []
    for path in sorted(ROOT.rglob("*")):
        assert not path.is_symlink()
        if path.is_file() and path != manifest:
            entries.append(f"{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(ROOT).as_posix()}")
    assert manifest.read_text().splitlines() == entries
    home = (ROOT / "index.html").read_text()
    assert "Coming soon" in home and "citation_" not in home
    assert f'rel="canonical" href="{URL}"' in home
    links = Links()
    links.feed(home)
    for href in links.links:
        url = urlsplit(href)
        if url.netloc:
            assert url.scheme == "https", href
            continue
        if url.scheme == "mailto":
            assert "@" in url.path
            continue
        assert not url.scheme, href
        if url.fragment:
            assert url.fragment in links.ids, href
        if url.path:
            target = (ROOT / url.path).resolve()
            assert target.is_relative_to(ROOT.resolve()) and target.exists(), href
    urls = ElementTree.parse(ROOT / "sitemap.xml")
    assert [item.text for item in urls.findall(".//{*}loc")] == [URL]
    print(f"Homepage checked with {len(entries)} files and {len(links.links)} links")


if __name__ == "__main__":
    check()
