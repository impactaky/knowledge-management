"""Fetch the locked browser packages from npm and copy the files the UI serves.

deno.lock is the lock file: it lists every package, including those bundled in
Mermaid, with its version and hash. Only the standard library is used.
"""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
import time
from urllib.request import urlopen

UI_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = UI_DIR / "static" / "browser-assets"
REGISTRY = "https://registry.npmjs.org"
ASSETS = {
    "katex": {"dist/katex.min.css": "katex.min.css", "dist/katex.min.js": "katex.min.js"},
    "mermaid": {"dist/mermaid.min.js": "mermaid.min.js"},
    "water.css": {"out/water.min.css": "water.min.css"},
}
FONT_RE = re.compile(r"dist/(fonts/[^/]+)")
NOTICE_RE = re.compile(r"(licen[cs]e|notice|copying)[^/]*", re.I)


def fetch(name: str, version: str, integrity: str) -> bytes:
    url = f"{REGISTRY}/{name}/-/{name.rsplit('/', 1)[-1]}-{version}.tgz"
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                data = response.read()
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    algorithm, expected = integrity.split("-", 1)
    if base64.b64encode(hashlib.new(algorithm, data).digest()).decode() != expected:
        raise ValueError(f"Integrity check failed: {url}")
    return data


def package_files(data: bytes) -> dict[str, bytes]:
    """Read regular files; npm archives have one top-level directory of any name."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        return {member.name.split("/", 1)[1]: archive.extractfile(member).read()
                for member in archive if member.isfile() and "/" in member.name}


def write(root: Path, relative: str, content: bytes) -> None:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def build(root: Path) -> int:
    lock = json.loads((UI_DIR / "deno.lock").read_text(encoding="utf-8"))["npm"]
    packages = []
    for specifier in sorted(lock):
        # A suffix after "_" names resolved peers, not another version.
        name, version = re.match(r"(@?[^@]+)@([^_]+)", specifier).groups()
        packages.append((name, version, lock[specifier]["integrity"]))

    manifest = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        archives = pool.map(lambda package: fetch(*package), packages)
        for (name, version, _), data in zip(packages, archives):
            files = package_files(data)
            for source, target in ASSETS.get(name, {}).items():
                write(root, target, files[source])
            notices = []
            for path in sorted(files):
                if name == "katex" and (font := FONT_RE.fullmatch(path)):
                    write(root, font[1], files[path])
                if NOTICE_RE.fullmatch(path):
                    target = f"licenses/{name.replace('/', '_')}@{version}/{path}"
                    write(root, target, files[path])
                    notices.append(target)
            license_name = json.loads(files["package.json"]).get("license") or "See package metadata"
            manifest.append({"name": name, "version": version, "license": license_name, "notices": notices})
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    write(root, "third-party.json", text.encode("utf-8"))
    return len(manifest)


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        staged = Path(directory) / "browser-assets"
        count = build(staged)
        if OUTPUT_DIR.exists():
            shutil.rmtree(OUTPUT_DIR)
        shutil.copytree(staged, OUTPUT_DIR)
    print(f"Generated browser assets in {OUTPUT_DIR} ({count} locked packages)")


if __name__ == "__main__":
    main()
