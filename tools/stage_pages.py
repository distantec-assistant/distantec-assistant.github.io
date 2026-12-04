#!/usr/bin/env python3
"""Stage only the files served by the catalog's GitHub Pages site."""
from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import re
import shutil
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
HOST = "games.distantec.app"
ORIGIN = f"https://{HOST}"

GAME_FOLDERS = (
    "bukvograd", "bukvograd-2", "maze", "maze-2", "novogodnee-priklyuchenie",
    "pary", "pary-2", "raskraska", "tsifrograd", "tsifrograd-2", "uzory", "uzory-2",
)
COVERS = (
    "bukvograd-2.svg", "bukvograd.webp", "maze-2.svg", "maze.webp",
    "novogodnee-priklyuchenie.svg", "pary-2.svg", "pary.webp", "raskraska.webp",
    "red-car.webp", "tsifrograd-2.webp", "tsifrograd.webp", "uzory-2.svg", "uzory.webp",
)
AUDIO_BANKS = ("bukvograd", "pary", "tsifrograd", "tsifrograd-2", "tsifrograd-lab", "uzory")
MODULES = ("app.mjs", "art.css", "art.mjs", "journey.mjs", "model.mjs", "narration.mjs", "progress.mjs", "style.css")
# Separate project site; the account's custom domain passes through to it.
# Never add a placeholder /red-car/ to this deployment.
EXTERNAL_PROJECT_ROUTES = {"/red-car/", "/red-car", "/red-car/index.html"}


# Legacy games use inline scripts/styles; removing those allowances requires a
# separate migration. Keep media data URLs for the standalone HTML releases.
CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "media-src 'self' data: blob:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'"
)


def stage_html(source: Path, destination: Path) -> None:
    html = source.read_text(encoding="utf-8")
    if re.search(r"""http-equiv\s*=\s*['"]content-security-policy['"]""", html, re.I):
        # Do not replace an existing, game-specific policy (for example Pary 2).
        shutil.copyfile(source, destination)
        return
    head = re.search(r"<head(?:\s[^>]*)?>", html, re.I)
    if not head:
        raise ValueError(f"No head element in runtime page: {source.name}")
    # Insert before the first active resource without moving the charset tag.
    charset = re.match(r"""\s*<meta\s+charset\s*=\s*[^>]+>""", html[head.end():], re.I)
    pos = head.end() + (charset.end() if charset else 0)
    meta = f'\n<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
    destination.write_text(html[:pos] + meta + html[pos:], encoding="utf-8")


class Links(HTMLParser):
    keys = {
        "a": ("href",), "link": ("href",), "script": ("src",), "img": ("src",),
        "audio": ("src",), "video": ("src", "poster"), "source": ("src",),
        "iframe": ("src",), "image": ("href", "xlink:href"),
    }

    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        for name, value in attributes:
            if value and name in self.keys.get(tag, ()):
                self.refs.append((tag, value))


def release_files(root: Path) -> set[PurePosixPath]:
    names = {
        ".nojekyll", "CNAME", "index.html", "nes/index.html", "nes/arcade.css",
        "nes/blob-man/index.html", "nes/blob-man/cover.png", "nes/blob-man/cover.svg",
        "nes/blob-man/rules.js", "nes/blob-man/game.js",
        # Keep the old URL and its separate local-storage key without listing it in the catalog.
        "tsifrograd-lab/index.html",
        *COVERS, *(f"{name}/index.html" for name in GAME_FOLDERS),
        *(f"{name}/{module}" for name in ("tsifrograd-2", "tsifrograd-lab") for module in MODULES),
    }
    for bank in AUDIO_BANKS:
        files = sorted((root / bank / "audio").glob("*.mp3"))
        if not files:
            raise ValueError(f"No runtime voice assets found for {bank}")
        names.update(path.relative_to(root).as_posix() for path in files)

    paths = {PurePosixPath(name) for name in names}
    for path in sorted(paths):
        source = root / path
        if not source.is_file() or source.resolve() != source:
            raise ValueError(f"Missing file or symlink in Pages release: {path}")
    if (root / "CNAME").read_text(encoding="utf-8").strip() != HOST:
        raise ValueError(f"Expected CNAME to remain {HOST}")
    return paths


def validate_refs(root: Path, paths: set[PurePosixPath]) -> None:
    def check(path: PurePosixPath, tag: str, reference: str) -> None:
        if reference.startswith(("#", "data:", "blob:", "mailto:", "tel:")):
            return
        base = f"{ORIGIN}/{path.parent.as_posix()}/" if path.name == "index.html" and path.parent != PurePosixPath(".") else f"{ORIGIN}/{path.as_posix()}"
        url = urlsplit(urljoin(base, reference))
        if url.netloc != HOST or url.scheme not in ("http", "https"):
            if tag != "a":
                raise ValueError(f"Unexpected external runtime resource in {path}: {reference}")
            return
        if tag == "a" and url.path in EXTERNAL_PROJECT_ROUTES:
            return
        target = PurePosixPath(unquote(url.path).lstrip("/"))
        if target not in paths and target / "index.html" not in paths:
            raise ValueError(f"Unpublished {tag} reference in {path}: {reference}")

    for path in sorted(paths):
        if path.suffix == ".html":
            parser = Links()
            parser.feed((root / path).read_text(encoding="utf-8"))
            for tag, ref in parser.refs:
                check(path, tag, ref)
        if path.suffix == ".mjs":
            for ref in re.findall(r"""\bfrom\s+['"]([.][^'"]+)['"]""", (root / path).read_text(encoding="utf-8")):
                check(path, "module", ref)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for the release artifact")
    args = parser.parse_args()
    out = args.out.resolve()
    try:
        # Never clear or write into an existing directory, even when it is this checkout.
        if args.out.is_symlink() or out.exists():
            raise ValueError(f"Output directory already exists: {out}")
        paths = release_files(ROOT)
        validate_refs(ROOT, paths)
        out.mkdir(parents=True, exist_ok=False)
        for path in sorted(paths):
            destination = out / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix == ".html":
                stage_html(ROOT / path, destination)
            else:
                shutil.copyfile(ROOT / path, destination)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Pages staging failed: {error}\n")
    print(f"Staged {len(paths)} runtime files in {out}")


if __name__ == "__main__":
    main()
