#!/usr/bin/env python3
"""Publish a compiled or exchange directory as a Typologue language-pack archive."""

import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    root = args.pack.resolve(strict=True)
    manifest_path = root / "manifest.json"
    with manifest_path.open("rb") as manifest:
        descriptor = json.load(manifest)
    payloads = descriptor["files"]
    if descriptor.get("format") == "typologue-language-exchange":
        if descriptor.get("exchangeVersion") != 1 or "schemaVersion" in descriptor:
            parser.error("Unsupported exchange manifest version")
        datasets = descriptor.get("datasets", [])
        if len(datasets) != 1 or datasets[0].get("id") != "dictionary-senses":
            parser.error("Exchange version 1 requires one dictionary-senses dataset")
        payloads = payloads + datasets
    elif descriptor.get("schemaVersion") != 1:
        parser.error("Unsupported compiled pack manifest version")
    files = {"manifest.json": manifest_path}
    for entry in payloads:
        relative = entry["path"]
        path = (root / relative).resolve(strict=True)
        if relative in files or not path.is_relative_to(root) or not path.is_file():
            parser.error(f"Invalid payload path: {relative}")
        if path.stat().st_size != entry["bytes"]:
            parser.error(f"Payload length does not match the manifest: {relative}")
        with path.open("rb") as payload:
            if hashlib.file_digest(payload, "sha256").hexdigest() != entry["sha256"]:
                parser.error(f"Payload checksum does not match the manifest: {relative}")
        files[relative] = path
    # Exclusive creation preserves any previously published archive.
    with args.archive.open("xb") as output:
        try:
            with tarfile.open(fileobj=output, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for relative, path in files.items():
                    info = archive.gettarinfo(str(path), relative)
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ""
                    info.mode = 0o644
                    with path.open("rb") as payload:
                        archive.addfile(info, payload)
        except (OSError, ValueError, tarfile.TarError):
            args.archive.unlink()
            raise


if __name__ == "__main__":
    main()
