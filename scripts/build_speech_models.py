#!/usr/bin/env python3
"""Download pinned Sherpa-ONNX VITS voices and package portable Typologue .tar archives."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = REPO_ROOT / "speech-models"

VCTK_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-vctk.tar.bz2"
VCTK_SHA256 = "4f0a02db66914b3760b144cebc004e65dd4d1aeef43379f2b058849e74002490"

MIMIC3_KO_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-mimic3-ko_KO-kss_low.tar.bz2"
MIMIC3_KO_SHA256 = "f015d1d15a52ed00d6fe22757c5ef4a74283c53daf829c838fa5c22616ed789c"
MIMIC3_KO_LICENSE_URL = (
    "https://raw.githubusercontent.com/MycroftAI/mimic3-voices/"
    "b8b580fb51afe60fa0abbfaf53df52672f58127b/voices/ko_KO/kss_low/LICENSE"
)
MIMIC3_KO_LICENSE_SHA256 = "e052310c1e6d75057abe231ba94b7f2eedee1aec4a0c5c658c8151f6f8c05fd8"
ESPEAK_LICENSE_URL = "https://raw.githubusercontent.com/espeak-ng/espeak-ng/master/COPYING"
ESPEAK_LICENSE_SHA256 = "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"

ESPEAK_KO_FILES = [
    "phondata",
    "phonindex",
    "phontab",
    "intonations",
    "ko_dict",
    "en_dict",
    "lang/ko",
]

VCTK_LICENSE_TEXT = """Sherpa-ONNX VITS VCTK English Neural Voice (Quantized INT8)

Upstream model archive:
  https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-vctk.tar.bz2

Component licenses and attribution:
1. CSTR VCTK Corpus (Version 0.92, University of Edinburgh)
   Licensed under Creative Commons Attribution 4.0 International (CC BY 4.0):
   https://creativecommons.org/licenses/by/4.0/
   Yamagishi, J., Veaux, C., & MacDonald, K. (2019). CSTR VCTK Corpus:
   English Multi-speaker Corpus for CSTR Voice Cloning Toolkit (version 0.92).

2. Coqui TTS VITS VCTK pretrained checkpoint
   Licensed under Mozilla Public License 2.0 (MPL-2.0):
   https://github.com/coqui-ai/TTS/blob/dev/LICENSE.txt

3. k2-fsa / sherpa-onnx ONNX export and INT8 quantization
   Licensed under Apache License 2.0:
   https://github.com/k2-fsa/sherpa-onnx/blob/master/LICENSE
"""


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


def build_en_vctk(cache_dir: Path, output_root: Path) -> dict:
    archive = ensure_download(VCTK_URL, cache_dir / "vits-vctk.tar.bz2", VCTK_SHA256)
    with tempfile.TemporaryDirectory(prefix="typologue-speech-en-") as tmp_str:
        tmp = Path(tmp_str)
        extracted = tmp / "extracted"
        stage_root = tmp / "stage"
        speech_dir = stage_root / "speech"
        extracted.mkdir()
        speech_dir.mkdir(parents=True)

        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(extracted, filter="data")

        src = extracted / "vits-vctk"
        shutil.copy2(src / "vits-vctk.int8.onnx", speech_dir / "model.onnx")
        shutil.copy2(src / "tokens.txt", speech_dir / "tokens.txt")
        shutil.copy2(src / "lexicon.txt", speech_dir / "lexicon.txt")
        (speech_dir / "LICENSE.txt").write_text(VCTK_LICENSE_TEXT, encoding="utf-8")

        notice = (
            "Typologue Sherpa-ONNX VITS speech model v1\n"
            "Title VCTK English Neural Voice (INT8)\n"
            "Language en\n"
            f"Source {VCTK_URL}\n"
        )
        (speech_dir / "NOTICE.txt").write_text(notice, encoding="utf-8")

        members = sorted(["LICENSE.txt", "NOTICE.txt", "model.onnx", "tokens.txt", "lexicon.txt"])
        sums_lines = [f"{sha256_file(speech_dir / name)}  {name}" for name in members]
        (speech_dir / "SHA256SUMS").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

        archive_name = "sherpa-vits-vctk-en.tar"
        out_dir = output_root / "en"
        out_tar = out_dir / archive_name
        write_ustar(stage_root, "speech", out_tar)

        tar_sha = sha256_file(out_tar)
        (out_dir / "SHA256SUMS").write_text(f"{tar_sha}  {archive_name}\n", encoding="utf-8")
        return {
            "language": "en",
            "archive": str(out_tar.relative_to(REPO_ROOT)),
            "bytes": out_tar.stat().st_size,
            "sha256": tar_sha,
            "model_onnx_sha256": sha256_file(speech_dir / "model.onnx"),
        }


def build_ko_mimic3(cache_dir: Path, output_root: Path) -> dict:
    archive = ensure_download(
        MIMIC3_KO_URL, cache_dir / "vits-mimic3-ko_KO-kss_low.tar.bz2", MIMIC3_KO_SHA256
    )
    model_license = ensure_download(
        MIMIC3_KO_LICENSE_URL, cache_dir / "mimic3-kss-LICENSE", MIMIC3_KO_LICENSE_SHA256
    )
    espeak_license = ensure_download(
        ESPEAK_LICENSE_URL, cache_dir / "espeak-ng-COPYING", ESPEAK_LICENSE_SHA256
    )

    with tempfile.TemporaryDirectory(prefix="typologue-speech-ko-") as tmp_str:
        tmp = Path(tmp_str)
        extracted = tmp / "extracted"
        stage_root = tmp / "stage"
        speech_dir = stage_root / "speech"
        (speech_dir / "espeak-ng-data" / "lang").mkdir(parents=True)
        extracted.mkdir()

        with tarfile.open(archive, "r:bz2") as tf:
            tf.extractall(extracted, filter="data")

        src = extracted / "vits-mimic3-ko_KO-kss_low"
        shutil.copy2(src / "ko_KO-kss_low.onnx", speech_dir / "model.onnx")
        shutil.copy2(src / "tokens.txt", speech_dir / "tokens.txt")
        shutil.copy2(model_license, speech_dir / "LICENSE.txt")
        shutil.copy2(espeak_license, speech_dir / "espeak-ng-data" / "LICENSE.txt")

        espeak_members = ["espeak-ng-data/LICENSE.txt"]
        for rel in ESPEAK_KO_FILES:
            shutil.copy2(src / "espeak-ng-data" / rel, speech_dir / "espeak-ng-data" / rel)
            espeak_members.append(f"espeak-ng-data/{rel}")

        notice = (
            "Typologue Sherpa-ONNX VITS speech model v1\n"
            "Title Mimic 3 KSS Korean\n"
            "Language ko\n"
            f"Source {MIMIC3_KO_URL}\n"
        )
        (speech_dir / "NOTICE.txt").write_text(notice, encoding="utf-8")

        members = sorted(["LICENSE.txt", "NOTICE.txt", "model.onnx", "tokens.txt", *espeak_members])
        sums_lines = [f"{sha256_file(speech_dir / name)}  {name}" for name in members]
        (speech_dir / "SHA256SUMS").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

        archive_name = "sherpa-vits-mimic3-kss-ko.tar"
        out_dir = output_root / "ko"
        out_tar = out_dir / archive_name
        write_ustar(stage_root, "speech", out_tar)

        tar_sha = sha256_file(out_tar)
        (out_dir / "SHA256SUMS").write_text(f"{tar_sha}  {archive_name}\n", encoding="utf-8")
        return {
            "language": "ko",
            "archive": str(out_tar.relative_to(REPO_ROOT)),
            "bytes": out_tar.stat().st_size,
            "sha256": tar_sha,
            "model_onnx_sha256": sha256_file(speech_dir / "model.onnx"),
        }


BUILDERS = {
    "en": build_en_vctk,
    "ko": build_ko_mimic3,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / ".local/share/typologue/model-build-tmp",
        help="Temporary download cache directory for upstream Sherpa-ONNX archives",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=OUTPUT_ROOT,
        help="Destination root directory (default: resources/speech-models)",
    )
    parser.add_argument(
        "--only",
        choices=sorted(BUILDERS.keys()),
        nargs="+",
        help="Build only the specified language voice(s)",
    )
    args = parser.parse_args()

    selected = args.only or list(BUILDERS.keys())
    results = []
    for lang in selected:
        info = BUILDERS[lang](args.cache_dir, args.output_root)
        results.append(info)
        print(
            f"[OK] {info['language']}: {info['archive']} "
            f"({info['bytes']:,} bytes, tar sha256={info['sha256'][:16]}..., "
            f"model.onnx sha256={info['model_onnx_sha256'][:16]}...)"
        )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
