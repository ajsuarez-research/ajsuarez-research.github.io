"""Assemble the research site from versioned, checksummed paper releases."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ORIGIN = "https://research.ajsuarez.com/"
ORG = "ajsuarez-research"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


def sums(items):
    return "".join(f"{digest(items[name])}  {name}\n" for name in sorted(items)).encode()


def unpack(blob, edition):
    require(digest(blob) == edition["sha256"], "Release ZIP digest mismatch")
    with ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        require(len(names) == len(set(n.casefold() for n in names)), "Duplicate ZIP entry")
        for entry in z.infolist():
            name = entry.filename
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and name == path.as_posix()
                    and not any(x in name for x in "\\:\r\n") and not stat.S_ISLNK(entry.external_attr >> 16),
                    f"Unexpected archive entry {name}")
        payload = {name: z.read(name) for name in names}
    require(payload.pop("SHA256SUMS") == sums(payload), "Release checksum inventory differs")
    evidence = payload["verification/build-evidence.json"]
    require(digest(evidence) == edition["evidence_sha256"], "Unexpected build evidence")
    run = json.loads(evidence)
    slug, tag = edition["slug"], edition["version"]
    require((run["repository"], run["commit"], run["version"], run["run_id"], run["attempt"])
            == (f"{ORG}/{slug}", edition["commit"], tag, edition["run"], edition["attempt"]),
            "Wrong GitHub run")
    record = json.loads(payload["verification/verification-record.json"])
    checks = record["checks"]
    standard = run["standard"]
    require(standard["sandboxed"] is True and standard["exit"] == 0 and
            standard["judgement"] == "accepted" and standard["judgements"] == {"Lean default": "success"}
            and run["prior"] == checks["replay"]["prior"], "Replay evidence mismatch")
    require(run["source_sha256"] == digest(payload[f"{tag}/{slug}-lean-{tag}.zip"])
            == record["lean"]["source_archive"]["sha256"] and
            run["axiom_answers_sha256"] == checks["evidence_sha256"]["rerun_answers"],
            "Lean source or axiom audit mismatch")
    for name, info in record["paper"]["editions"].items():
        require(digest(payload[name + ".pdf"]) == info["pdf_sha256"], f"Changed PDF {name}")
    return payload


def replace_once(text, old, new):
    require(text.count(old) == 1, f"Expected exactly one {old!r}")
    return text.replace(old, new, 1)


def link_deposits(root, edition):
    """Activate published identifiers without changing the signed release files."""
    page = (root / "index.html").read_text()
    guide = (root / "llms.txt").read_text()
    bibliography = (root / "citations.bib").read_text()
    for doi in edition.get("published_dois", []):
        require(re.fullmatch(r"10\.5281/zenodo\.\d+", doi) and
                f"doi = {{{doi}}}" in bibliography, "Unexpected Zenodo DOI")
        url = "https://doi.org/" + doi
        page = replace_once(page, f"DOI reserved · {doi}", f'DOI · <a href="{url}">{doi}</a>')
        guide = replace_once(guide, f"DOI (reserved) · {doi}", f"DOI · [{doi}]({url})")
    (root / "index.html").write_text(page)
    (root / "llms.txt").write_text(guide)


def add_navigation(root, edition):
    """Link the standalone reader back to the catalog and the build that produced it."""
    version = edition["version"]
    repo = f"https://github.com/{ORG}/{edition['slug']}"
    run = f"{repo}/actions/runs/{edition['run']}/attempts/{edition['attempt']}"
    release = f"{repo}/releases/tag/{version}"
    for name in ("index.html", "verification/index.html", f"{version}/reader/index.html"):
        path = root / name
        page = path.read_text()
        prefix = "../" * len(Path(name).parts)
        for cls in ("who", "brand"):
            page, n = re.subn(f'<a class="{cls}" href="[^"]*">', f'<a class="{cls}" href="{prefix}">', page)
            require(n == 1, f"Unexpected {cls} link")
        menu = '<nav id="nav" aria-label="Paper navigation">'
        page = replace_once(page, menu, menu + f'<a href="{prefix}">Research home</a>')
        extra = '<div class="extra">'
        page = replace_once(page, extra, extra + f'<a href="{repo}">GitHub repository</a>')
        if name == "index.html":
            mark = '<a class="button action-find"'
            page = replace_once(page, mark, f'<a class="button" href="{release}">GitHub release</a>' + mark)
        if name == "verification/index.html":
            page = replace_once(page,
                "<p><strong>Public GitHub Actions check runs:</strong> No public Actions receipt is recorded for this archive.</p>",
                f'<p><a href="{run}">GitHub Actions run {edition["run"]}</a> rebuilt '
                f'<a href="{repo}/commit/{edition["commit"]}">commit {edition["commit"][:10]}</a>, '
                'compared the axiom audit and replayed the proofs with the standard Lean kernel. '
                'The separate Nanoda result comes from the earlier verification of these proof inputs. '
                f'<a href="build-evidence.json">Download the run evidence</a> · '
                f'<a href="{release}">Release {version}</a> · <a href="../SHA256SUMS">Site checksums</a></p>')
            key = '<tr><td><span class="verify-field" aria-hidden="true">Artifact</span><a href="build-record.txt">'
            row = ('<tr><td><span class="verify-field" aria-hidden="true">Artifact</span>'
                   '<a href="build-evidence.json">GitHub Actions build evidence</a></td>'
                   '<td><span class="verify-field" aria-hidden="true">Details</span>JSON</td>'
                   '<td><span class="verify-field" aria-hidden="true">SHA-256</span>'
                   f'<span class="verify-hash">{edition["evidence_sha256"]}</span></td></tr>')
            page = replace_once(page, key, row + key)
        path.write_text(page)


def write_manifest(root):
    path = root / "preview-manifest.json"
    data = json.loads(path.read_bytes())
    inventory = files(root)
    inventory.pop(path.name)
    paper = data["papers"][0]
    paper["page_bytes"] = len(inventory[paper["page"]])
    reader = str(PurePosixPath(paper["reader"]).parent) + "/"
    paper["reader_bytes"] = sum(len(b) for name, b in inventory.items() if name.startswith(reader))
    data["files"] = {k: {"sha256": digest(b), "bytes": len(b)} for k, b in sorted(inventory.items())}
    data["file_count"] = len(inventory)
    data["total_bytes"] = sum(map(len, inventory.values()))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    (root / "SHA256SUMS").write_bytes(sums(files(root)))


def assemble(dest, assets=None):
    home = files(HERE / "site")
    require(home.pop("SHA256SUMS") == sums(home), "Homepage inputs have changed")
    if dest.exists():
        require(dest.resolve() == HERE / "build" and not dest.is_symlink(), "Unexpected output path")
        shutil.rmtree(dest)
    shutil.copytree(HERE / "site", dest)
    (dest / "SHA256SUMS").unlink()
    guide = ["# Research · Adam J. Suarez\n"]
    paths = [""]
    for edition in json.loads((HERE / "papers.json").read_text()):
        slug, tag = edition["slug"], edition["version"]
        require(re.fullmatch(r"[a-z0-9-]+", slug) and re.fullmatch(r"v\d+\.\d+\.\d+", tag), "Invalid edition")
        filename = f"{slug}-{tag}.zip"
        if assets:
            blob = (assets / filename).read_bytes()
        else:
            url = f"https://github.com/{ORG}/{slug}/releases/download/{tag}/{filename}"
            with urlopen(url, timeout=120) as response:
                blob = response.read()
        payload = unpack(blob, edition)
        root = dest / slug
        root.mkdir()
        for name, data in payload.items():
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        add_navigation(root, edition)
        if edition.get("published_dois"):
            link_deposits(root, edition)
        directory = ORIGIN + slug + "/"
        text = (root / "llms.txt").read_text()
        text += f"\n- [GitHub Actions evidence](verification/build-evidence.json)\n"
        text = re.sub(r"\]\((?!https?://)", "](" + directory, text)
        (root / "llms.txt").write_text(text)
        guide.append(re.sub(r"^(#+) ", r"#\1 ", text, flags=re.M))
        paths.extend([slug + "/" + name for name in ("", "reading.pdf", "verification/", f"{tag}/reader/")])
        write_manifest(root)
    (dest / "llms.txt").write_text("\n".join(guide))
    (dest / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{ORIGIN}{path}</loc></url>\n" for path in paths) + "</urlset>\n")
    (dest / "SHA256SUMS").write_bytes(sums(files(dest)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, help="Read the release ZIPs from this directory")
    assemble(HERE / "build", parser.parse_args().assets)
