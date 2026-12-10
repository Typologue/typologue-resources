#!/usr/bin/env python3
"""Fetch public draft inputs into resources/sources with a bounded download size."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

import cmudict
import ipadic
import kanjidic2
import krdict
import openjlpt
import wordnet

REPO_ROOT = Path(__file__).resolve().parents[1]
ROOT = REPO_ROOT / "language-packs/sources"
MODELS_ROOT = REPO_ROOT / "language-models"
RECORDINGS = json.loads((REPO_ROOT / "language-packs/definitions/en/curriculum/recordings.json").read_text(encoding="utf-8"))
JMDICT = "3.6.2%2B20261201004531"
ECDICT = "39cfb9672c0906b63569e0453c2e6abfb9ab182a"
IRODORI = "https://www.irodori.jpf.go.jp/assets/data"
TATOEBA = "https://downloads.tatoeba.org/exports/per_language"
PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/ljspeech/medium"
NOTO = "https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004"
URLS = {
    f"ja/{ipadic.ARCHIVE}": ipadic.URL,
    f"ja/{kanjidic2.ARCHIVE}": kanjidic2.URL,
    f"ko/{krdict.ARCHIVE}": krdict.URL,
    "ja/jmdict.tgz": f"https://github.com/scriptin/jmdict-simplified/releases/download/{JMDICT}/jmdict-eng-{JMDICT}.json.tgz",
    "ja/tomoshi.db.zst": "https://github.com/tomoshi-app/tomoshi-dict-data/releases/download/v2026-11-16/tomoshi-dict-open.db.zst",
    "en/ecdict.csv": f"https://raw.githubusercontent.com/skywind3000/ECDICT/{ECDICT}/ecdict.csv",
    "en/ecdict-license.txt": f"https://raw.githubusercontent.com/skywind3000/ECDICT/{ECDICT}/LICENSE",
    "ja/aozora-soseki-789.zip": "https://www.aozora.gr.jp/cards/000148/files/789_ruby_5639.zip",
    "ja/irodori-lesson-1.pdf": f"{IRODORI}/starter/pdf/X_L01.pdf",
    "ja/irodori-lesson-1-audio.zip": f"{IRODORI}/starter/audio/01/X_audio_L01.zip",
    "ja/irodori-grammar.pdf": f"{IRODORI}/Grammar_all.pdf",
    "en/gutenberg-grammar.txt": "https://www.gutenberg.org/cache/epub/14070/pg14070.txt",
    "ja/nitech-voice-1.05.tgz": "https://downloads.sourceforge.net/project/open-jtalk/HTS%20voice/hts_voice_nitech_jp_atr503_m001-1.05/hts_voice_nitech_jp_atr503_m001-1.05.tar.gz",
    "shared/fonts/NotoSansCJKsc-Regular.otf": f"{NOTO}/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf",
    "shared/fonts/NotoSansCJK-LICENSE.txt": f"{NOTO}/LICENSE",
    **{f"en/piper/ljspeech-{file}": f"{PIPER}/{file}" for file in (
        "en_US-ljspeech-medium.onnx", "en_US-ljspeech-medium.onnx.json", "MODEL_CARD"
    )},
    **{f"shared/{tag}_sentences.tsv.bz2": f"{TATOEBA}/{tag}/{tag}_sentences_detailed.tsv.bz2" for tag in ("eng", "jpn", "cmn")},
    **{f"shared/{pair}.tsv.bz2": f"{TATOEBA}/{pair[:3]}/{pair}_links.tsv.bz2" for pair in ("jpn-eng", "jpn-cmn", "eng-cmn")},
    **{f"en/{item['file']}": item["url"] for item in RECORDINGS.values()},
    **{f"ja/{path}": url for path, url in openjlpt.URLS.items()},
    **{f"en/{path}": url for path, url in cmudict.URLS.items()},
    f"en/{wordnet.ARCHIVE}": wordnet.URL,
}
PINNED = {f"ko/{krdict.ARCHIVE}": krdict.SHA256, f"ja/{ipadic.ARCHIVE}": ipadic.SHA256,
          f"ja/{kanjidic2.ARCHIVE}": kanjidic2.SHA256,
          **{f"en/{item['file']}": item["sha256"] for item in RECORDINGS.values()},
          **{f"ja/{path}": digest for path, digest in openjlpt.HASHES.items()},
          **{f"en/{path}": digest for path, digest in cmudict.HASHES.items()},
          f"en/{wordnet.ARCHIVE}": wordnet.SHA256}
MODELS = {
    "qwen2.5-0.5b": ("Qwen2.5-0.5B-Instruct-GGUF", "9217f5db79a29953eb74d5343926648285ec7e67"),
    "qwen2.5-1.5b": ("Qwen2.5-1.5B-Instruct-GGUF", "91cad51170dc346986eccefdc2dd33a9da36ead9"),
}

OVERVIEW_MODEL = "bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF"
OVERVIEW_REVISION = "ae44f08e1392f39c0e474af10c3ff8355c8b6688"
OVERVIEW_FILE = "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
OVERVIEW_SHA256 = "2fde00ce69dd4899c70d020845e2638353015bba0fdf161b3eb965f2bca4464e"
OVERVIEW_LICENSE_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"


def download(item):
    name, url = item
    destination = ROOT / name
    downloaded = not destination.is_file()
    source = destination
    if downloaded:
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = destination.with_name(destination.name + ".part")
        subprocess.run([
            "curl", "--fail", "--location", "--silent", "--show-error", "--retry", "2",
            "--connect-timeout", "20", "--max-time", "300", "--max-filesize", "144000000",
            url, "--output", source,
        ], check=True)
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if name in PINNED and digest != PINNED[name]:
        raise ValueError(f"SHA-256 mismatch for {source}")
    if downloaded:
        source.replace(destination)
    return name, {"url": url, "bytes": destination.stat().st_size, "sha256": digest}


def fetch_overview_model(hf):
    output = MODELS_ROOT / "qwen3-4b-instruct-2507"
    weights = output / OVERVIEW_FILE
    if not weights.is_file():
        subprocess.run([
            hf, "download", OVERVIEW_MODEL, OVERVIEW_FILE, "--revision",
            OVERVIEW_REVISION, "--local-dir", output,
        ], check=True)
    with weights.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != OVERVIEW_SHA256:
            raise ValueError(f"SHA-256 mismatch for {weights}")
    if not (output / "LICENSE").is_file():
        subprocess.run([
            hf, "download", "Qwen/Qwen3-4B-Instruct-2507", "LICENSE", "--revision",
            OVERVIEW_LICENSE_REVISION, "--local-dir", output,
        ], check=True)
    print(f"Verified overview model at {weights}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", action="store_true")
    parser.add_argument("--overview-model", action="store_true",
                        help="Fetch only the pinned Qwen3 overview-model candidate")
    parser.add_argument("--hf", default="hf")
    args = parser.parse_args()
    if args.overview_model:
        fetch_overview_model(args.hf)
        if not args.models:
            return
    with ThreadPoolExecutor(max_workers=3) as threads:
        sources = dict(threads.map(download, URLS.items()))
    (ROOT / "shared/receipts.json").write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded {len(sources)} inputs ({sum(item['bytes'] for item in sources.values())} bytes)")
    if args.models:
        for folder, (model, revision) in MODELS.items():
            output = MODELS_ROOT / folder
            subprocess.run([args.hf, "download", f"Qwen/{model}", model[:-5].lower() + "-q4_k_m.gguf",
                            "LICENSE", "--revision", revision, "--local-dir", output], check=True)
        output = MODELS_ROOT / "qwen2.5-0.5b-safetensors"
        subprocess.run([
            args.hf, "download", "Qwen/Qwen2.5-0.5B-Instruct", "--revision",
            "7ae557604adf67be50417f59c2c2f167def9a775", "config.json", "generation_config.json",
            "model.safetensors", "merges.txt", "tokenizer.json", "tokenizer_config.json",
            "vocab.json", "LICENSE", "--local-dir", output,
        ], check=True)


if __name__ == "__main__":
    main()
