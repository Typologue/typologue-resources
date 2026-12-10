# Typologue Resources

This repository holds all optional, externally loaded language packs, corpus packs, local model weights, and compiler scripts for Typologue. Nothing in this repository is required to build or launch `typologue-app`; learners install only the language packs, optional corpus packs, and local models they need.

## Directory layout

The top-level directories correspond to the external resource kinds that Typologue imports at runtime, organized by language or translation direction:

| Top-level directory | Resource kind | Layout and contents |
| --- | --- | --- |
| `language-packs/` | Per-language Language Packs & Corpus Packs (`.typopack`) | `definitions/{ja,en,ko,shared}/` holds tracked dictionaries, grammar catalogs, romaji rules, KanjiVG components, literary corpora, curriculum definitions, fonts, and notices.<br>`sources/{ja,en,ko,shared}/` holds fetched upstream public sources (local cache, Git-ignored).<br>`builds/{ja,en,ko}/` holds compiled per-language packs (`typologue-lang-<lang>` and `typologue-corpus-<lang>`). |
| `language-models/` | Local Language Models (`.tar` / `.gguf`) | Local quantized LLM weights (`qwen2.5-0.5b/`, `qwen2.5-1.5b/`, `qwen3-4b-instruct-2507/`, Git-ignored for multi-GB weights). |
| `translation-models/` | Offline Translation Models (`.tar`) | Git LFS-tracked INT8 CTranslate2 + SentencePiece models grouped by direction (`ja-en/`, `en-zh-CN/`, `ko-en/`) with `SHA256SUMS`. |
| `speech-models/` | Offline Neural Speech Models (`.tar`) | Git LFS-tracked Sherpa-ONNX VITS neural TTS voice packs grouped by language (`en/`, `ko/`) with `SHA256SUMS`. |
| `scripts/` | Build and archive tooling | `fetch.py`, `build_pack.py`, `archive_pack.py`, `build_translation_models.py`, `build_speech_models.py`, and dataset compilers. |
| `.github/workflows/build-packs.yml` | CI and Releases | Runs Python script tests on pushes/PRs; builds and publishes all per-language `.typopack` archives, LFS model archives, and `SHA256SUMS` to GitHub Releases on any tag push or manual dispatch. |

## Per-language pack structure

Typologue publishes language packs and corpus packs strictly **by language** without cross-language bundling:

- **Language Pack (`typologue-lang-<lang>.typopack`, `packKind: "language"`)**: The complete linguistic foundation for one target language — full offline dictionaries, lexical relations, classifications/exam tags, grammar catalogs, parallel Tatoeba sentence pairs (where available), morphological analyzer data (such as Lindera IPADIC for Japanese), and lenient typing input rules (such as complete Hepburn/Kunrei-shiki/Nihon-shiki Japanese romaji rules).
- **Corpus Pack (`typologue-corpus-<lang>.typopack`, `packKind: "corpus"`)**: Optional curated practice texts for one target language — short dialogues, beginner lessons, complete public-domain works, and accompanying lesson audio.

| Artifact | Kind | Language | Contents |
| --- | --- | --- | --- |
| `typologue-lang-ja.typopack` | Language Pack | Japanese (`ja`) | Full JMdict (`ja/en`), Tomoshi (`ja/zh-CN`), KANJIDIC2, OpenJLPT N5–N1 tags, Lindera IPADIC 2.7.0, Japanese grammar & expression catalogs, lenient romaji table, Tatoeba `ja` pairs |
| `typologue-corpus-ja.typopack` | Corpus Pack | Japanese (`ja`) | *I Am a Cat* and *The Cat Office* (complete Aozora Bunko editions), short reading lessons, Japanese café dialogues, and Open JTalk synthetic audio |
| `typologue-lang-en.typopack` | Language Pack | English (`en`) | Full ECDICT (`en/zh-CN`), Princeton WordNet 3.1 (`en/en`), CMUdict pronunciations, English exam tags, Tatoeba `en` pairs |
| `typologue-corpus-en.typopack` | Corpus Pack | English (`en`) | VOA Learning English Level 1 Lessons 1–6 (with original publisher MP3s and Piper clips), *Welcome!*, and Kirkham's *English Grammar in Familiar Lectures* |
| `typologue-lang-ko.typopack` | Language Pack | Korean (`ko`) | Full NIKL Korean Basic Dictionary (`ko/en`, `ko/zh-CN`, `ko/ja`), inflections, lexical relations, Korean grammar & expression catalogs |
| `typologue-corpus-ko.typopack` | Corpus Pack | Korean (`ko`) | Beginner Korean library dialogue sequence (*도서관에 가요*, *책을 빌려요*) |

Learners can install any combination of per-language Language Packs and optional Corpus Packs simultaneously in Typologue.

## Upstream data sources

| Data | Source and license |
| --- | --- |
| Japanese reading and literature | Complete Aozora Bunko editions of *I Am a Cat* (text 789) and *The Cat Office* (text 464), Irodori Starter Lesson 1 greetings, and original Typologue café dialogues. [Aozora notices](language-packs/definitions/ja/corpus/README.md) · [Irodori usage terms](https://www.irodori.jpf.go.jp/en/faq.html) |
| Japanese dictionaries and kanji | EDRDG JMdict (`jmdict-simplified`, CC-BY-SA-4.0), Tomoshi Simplified Chinese definitions (CC-BY-SA-4.0), KANJIDIC2 2026-334 (CC-BY-SA-4.0), OpenJLPT vocabulary levels (CC-BY-SA-4.0), Lindera 6.2.0 / IPADIC 2.7.0, and KanjiVG r20250816 visual components. |
| Japanese grammar and romaji rules | Original Typologue Japanese constructions, indexed expressions, curriculum level assignments, and complete lenient romaji input rules (`language-packs/definitions/ja/curriculum/japanese-romaji.json`). |
| English dictionaries and reading | Skywind ECDICT (MIT), Princeton WordNet 3.1, CMU Pronouncing Dictionary (BSD-2-Clause), VOA Learning English Level 1 Lessons 1–6 (public domain with VOA credit), and Project Gutenberg eBook 14070 (public domain in the United States). |
| Korean dictionary, grammar, and dialogues | National Institute of Korean Language Korean Basic Dictionary (CC-BY-SA-2.0-KR), original Typologue Korean constructions, indexed expressions, curriculum assignments, and beginner library dialogues. |
| Parallel sentence pairs | Tatoeba per-language sentence and link exports (CC-BY-2.0-FR). |
| Offline synthetic audio | Nitech HTS voice 1.05 with Open JTalk (Japanese, CC-BY-3.0) and Piper LJ Speech (English). |

## Building packs locally

Install system dependencies (`zstd`, `open-jtalk`, `open-jtalk-mecab-naist-jdic`, and a Python environment with `piper-tts==1.4.2` and `pathvalidate==3.3.1`), then fetch upstream sources and build:

```sh
python3 scripts/fetch.py

# Build all per-language Language Packs and Corpus Packs
python3 scripts/build_pack.py --all

# Or build a single language and kind
python3 scripts/build_pack.py --lang ja --kind language
python3 scripts/build_pack.py --lang ja --kind corpus

# Package a compiled directory into an importable .typopack archive
python3 scripts/archive_pack.py language-packs/builds/ja/typologue-lang-ja typologue-lang-ja.typopack
python3 scripts/archive_pack.py language-packs/builds/ja/typologue-corpus-ja typologue-corpus-ja.typopack
```

`fetch.py` records verified URLs, byte sizes, and SHA-256 digests in `language-packs/sources/receipts.json`. Use `--reuse-voices-from PATH` when rebuilding a corpus pack to reuse verified WAV files for unchanged lessons.

## Verification

```sh
python3 -m py_compile scripts/*.py
python3 -m unittest discover -s scripts -p "test_*.py" -v
```
