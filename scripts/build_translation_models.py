#!/usr/bin/env python3
"""Download pinned OPUS-MT checkpoints, convert to CTranslate2 INT8, and package Typologue .tar archives."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = REPO_ROOT / "translation-models"

MODELS = {
    "ja-en": {
        "title": "OPUS-MT Japanese to English",
        "direction": "ja-en",
        "archive_name": "opus-mt-ja-en-int8.tar",
        "url": "https://object.pouta.csc.fi/OPUS-MT-models/ja-en/opus-2019-12-18.zip",
        "zip_name": "opus-ja-en.zip",
        "zip_sha256": "64cba8697989961ff02bda5834b978345f72635b172f03b55eb4b9464004ced9",
        "source_tag": None,
    },
    "en-zh-CN": {
        "title": "OPUS-MT English to Simplified Chinese",
        "direction": "en-zh-CN",
        "archive_name": "opus-mt-en-zh-CN-int8.tar",
        "url": "https://object.pouta.csc.fi/Tatoeba-MT-models/eng-zho/opus-2020-07-17.zip",
        "zip_name": "opus-eng-zho.zip",
        "zip_sha256": "ab90e5583fa3ec46d8c5c50f106cbd65221978cd052c7e2059981439325ae24b",
        "source_tag": ">>cmn_Hans<<",
    },
    "ko-en": {
        "title": "OPUS-MT Korean to English",
        "direction": "ko-en",
        "archive_name": "opus-mt-ko-en-int8.tar",
        "url": "https://object.pouta.csc.fi/Tatoeba-MT-models/kor-eng/opus-2020-06-17.zip",
        "zip_name": "opus-kor-eng.zip",
        "zip_sha256": "dc9ebcec5e46f443a34812ed5a13f84ffa1b77100cfee0687935f6b4a5026434",
        "source_tag": None,
    },
}


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ensure_download(url: str, dest: Path, expected_sha256: str) -> Path:
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        subprocess.run(
            ["curl", "-fL", "--silent", "--show-error", "--retry", "2", url, "-o", str(part)],
            check=True,
        )
        part.replace(dest)
    actual = sha256_file(dest)
    if actual != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {dest}: {actual} != {expected_sha256}")
    return dest


def write_ustar(root: Path, top_dir: str, output_tar: Path) -> None:
    output_tar.parent.mkdir(parents=True, exist_ok=True)
    tmp_tar = output_tar.with_name(output_tar.name + ".part")
    base = root / top_dir
    entries = [base] + sorted(base.rglob("*"))
    with tarfile.open(tmp_tar, "w", format=tarfile.USTAR_FORMAT) as tf:
        for path in entries:
            arcname = path.relative_to(root).as_posix()
            info = tf.gettarinfo(str(path), arcname=arcname)
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mtime = 0
            if path.is_dir():
                info.mode = 0o755
                tf.addfile(info)
            else:
                info.mode = 0o644
                with path.open("rb") as stream:
                    tf.addfile(info, stream)
    tmp_tar.replace(output_tar)


def build_one(key: str, converter: Path, cache_dir: Path, output_root: Path) -> dict:
    spec = MODELS[key]
    zip_path = ensure_download(spec["url"], cache_dir / spec["zip_name"], spec["zip_sha256"])
    with tempfile.TemporaryDirectory(prefix=f"typologue-mt-{key}-") as tmp_str:
        tmp = Path(tmp_str)
        src_dir = tmp / "source"
        conv_dir = tmp / "converted"
        stage_root = tmp / "stage"
        payload_dir = stage_root / "translation"
        src_dir.mkdir()
        payload_dir.mkdir(parents=True)

        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(src_dir)

        subprocess.run(
            [
                str(converter),
                "--model_dir",
                str(src_dir),
                "--output_dir",
                str(conv_dir),
                "--quantization",
                "int8",
            ],
            check=True,
        )

        # Configure optional multilingual source language tag (e.g. >>cmn_Hans<<)
        config_path = conv_dir / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if spec["source_tag"]:
            vocab_path = conv_dir / "shared_vocabulary.json"
            if not vocab_path.is_file():
                vocab_path = conv_dir / "source_vocabulary.json"
            vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
            if spec["source_tag"] not in vocab:
                raise ValueError(f"Tag {spec['source_tag']} not in {vocab_path.name}")
            config["typologue_source_tag"] = spec["source_tag"]
        (payload_dir / "config.json").write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        shutil.copy2(conv_dir / "model.bin", payload_dir / "model.bin")
        shutil.copy2(src_dir / "source.spm", payload_dir / "source.spm")
        shutil.copy2(src_dir / "target.spm", payload_dir / "target.spm")

        vocab_files = []
        if (conv_dir / "shared_vocabulary.json").is_file():
            shutil.copy2(conv_dir / "shared_vocabulary.json", payload_dir / "shared_vocabulary.json")
            vocab_files.append("shared_vocabulary.json")
        else:
            for name in ("source_vocabulary.json", "target_vocabulary.json"):
                shutil.copy2(conv_dir / name, payload_dir / name)
                vocab_files.append(name)

        shutil.copy2(src_dir / "LICENSE", payload_dir / "LICENSE.txt")

        notice = (
            "Typologue CTranslate2 sentence translation model v1\n"
            f"Title {spec['title']}\n"
            f"Direction {spec['direction']}\n"
            f"Source {spec['url']}\n"
        )
        (payload_dir / "NOTICE.txt").write_text(notice, encoding="utf-8")

        members = sorted(
            ["LICENSE.txt", "NOTICE.txt", "config.json", "model.bin", "source.spm", "target.spm", *vocab_files]
        )
        sums_lines = [f"{sha256_file(payload_dir / name)}  {name}" for name in members]
        (payload_dir / "SHA256SUMS").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

        out_dir = output_root / spec["direction"]
        out_tar = out_dir / spec["archive_name"]
        write_ustar(stage_root, "translation", out_tar)

        tar_sha = sha256_file(out_tar)
        (out_dir / "SHA256SUMS").write_text(f"{tar_sha}  {spec['archive_name']}\n", encoding="utf-8")
        return {
            "direction": spec["direction"],
            "archive": str(out_tar.relative_to(REPO_ROOT)),
            "bytes": out_tar.stat().st_size,
            "sha256": tar_sha,
            "model_bin_sha256": sha256_file(payload_dir / "model.bin"),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--converter",
        type=Path,
        default=Path(os.environ.get("CT2_OPUS_MT_CONVERTER", shutil.which("ct2-opus-mt-converter") or "")),
        help="Path to ct2-opus-mt-converter executable (CTranslate2 4.9.2)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / ".local/share/typologue/model-build-tmp",
        help="Temporary download cache directory for upstream OPUS-MT zips",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=OUTPUT_ROOT,
        help="Destination root directory (default: resources/translation-models)",
    )
    parser.add_argument(
        "--only",
        choices=sorted(MODELS.keys()),
        nargs="+",
        help="Build only the specified translation direction(s)",
    )
    args = parser.parse_args()
    if not args.converter or not args.converter.is_file():
        parser.error("ct2-opus-mt-converter not found; install ctranslate2==4.9.2 and pass --converter")

    selected = args.only or list(MODELS.keys())
    results = []
    for key in selected:
        info = build_one(key, args.converter, args.cache_dir, args.output_root)
        results.append(info)
        print(
            f"[OK] {info['direction']}: {info['archive']} "
            f"({info['bytes']:,} bytes, tar sha256={info['sha256'][:16]}..., "
            f"model.bin sha256={info['model_bin_sha256'][:16]}...)"
        )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
