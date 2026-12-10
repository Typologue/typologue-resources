"""Stage the pinned Lindera IPADIC assets and publisher notice."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


SPEC = json.loads((Path(__file__).resolve().parents[1] / "language-packs/definitions/ja/curriculum/japanese-ipadic.json").read_text())
ARCHIVE = SPEC["archive"]
SHA256 = SPEC["sha256"]
URL = SPEC["url"]
SOURCE = SPEC["source"]


def stage(archive, pack):
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != SHA256:
            raise ValueError(f"SHA-256 mismatch for {archive}")
    destination = pack / SPEC["directory"]
    destination.mkdir(parents=True)
    with ZipFile(archive) as release:
        for name, expected in SPEC["files"].items():
            data = release.read(f"lindera-ipadic/{name}")
            if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
                raise ValueError(f"Unexpected IPADIC asset {name}")
            (destination / name).write_bytes(data)
    return {f'{SPEC["directory"]}/{name}' for name in SPEC["files"]}
