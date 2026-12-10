# Dedicated Offline Translation Models (`TranslationModel`)

This directory stores ready-to-import, checksum-verified CTranslate2 INT8 + SentencePiece bilingual translation archives tracked via Git LFS (`*.tar`), grouped by translation direction. Each `.tar` archive is directly importable in Typologue via **Resources -> Import** on desktop and mobile builds with CTranslate2 support.

## Included Git LFS Archives

| Direction | Archive (Git LFS) | Upstream Checkpoint | License | Size | Archive SHA-256 | `model.bin` SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- |
| `ja-en` | `ja-en/opus-mt-ja-en-int8.tar` | [OPUS-MT `ja-en` (2019-12-18)](https://object.pouta.csc.fi/OPUS-MT-models/ja-en/opus-2019-12-18.zip) | CC-BY-4.0 | 83,312,640 B | `3e052be2f1932be57cad0632f5f08bde8db021bfc70b3bb2e089dcb4c1db23b9` | `e96d00966af7ae59150ac8b84b83d68331860f4d02bdc290bac37ac3bb278c6b` |
| `en-zh-CN` | `en-zh-CN/opus-mt-en-zh-CN-int8.tar` | [Tatoeba-MT `eng-zho` (2020-07-17)](https://object.pouta.csc.fi/Tatoeba-MT-models/eng-zho/opus-2020-07-17.zip) (`typologue_source_tag: ">>cmn_Hans<<"`) | CC-BY-4.0 | 85,657,600 B | `1862c6f82c6f9d195d567a622d7e79bf2517b23c597a20f119d1fc3b7fab1403` | `b4fedbc97c2006f6d8fc089e58a2eb7385cb66b16a5dbbf136e23e6490fcfb80` |
| `ko-en` | `ko-en/opus-mt-ko-en-int8.tar` | [Tatoeba-MT `kor-eng` (2020-06-17)](https://object.pouta.csc.fi/Tatoeba-MT-models/kor-eng/opus-2020-06-17.zip) | CC-BY-4.0 | 85,811,200 B | `f6e66de46fa56db7427ef16075d9e783c5055fca8ba03d73bed9d73c36cd7052` | `b7b2f4f5cf67473fad4aa1758b6bca843150a4874fe97c73faaf5fa3437ecadd` |

For directions not covered by standalone OPUS-MT checkpoints (such as `ja-zh-CN` and `ko-zh-CN`), Typologue uses either an installed local GGUF language model (`language-models/`) or an opt-in remote LLM profile.

## Downloading via Git LFS

Clone this repository with Git LFS enabled, or pull the archives explicitly:

```sh
git lfs pull --include="translation-models/**/*.tar"
sha256sum -c translation-models/ja-en/SHA256SUMS
sha256sum -c translation-models/en-zh-CN/SHA256SUMS
sha256sum -c translation-models/ko-en/SHA256SUMS
```

## Reproducing from Upstream Checkpoints

Run `scripts/build_translation_models.py` with pinned CTranslate2 4.9.2 and SentencePiece 0.2.3 to download the upstream OPUS-MT zips, verify their SHA-256 digests, quantize to INT8, inject `typologue_source_tag` for `en-zh-CN`, and repackage the `.tar` archives:

```sh
python3 -m venv "$HOME/.local/share/typologue/ct2-builder"
"$HOME/.local/share/typologue/ct2-builder/bin/pip" install 'ctranslate2==4.9.2' 'sentencepiece==0.2.3'
python3 scripts/build_translation_models.py \
  --converter "$HOME/.local/share/typologue/ct2-builder/bin/ct2-opus-mt-converter"
```

Pass `--only ja-en`, `--only en-zh-CN`, or `--only ko-en` to rebuild a single direction.

## Archive Format and Importing into Typologue

Each `.tar` archive (`ustar` format) contains a top-level `translation/` directory with `config.json`, `model.bin`, `source.spm`, `target.spm`, `shared_vocabulary.json` (or `source_vocabulary.json` + `target_vocabulary.json`), `NOTICE.txt`, `LICENSE.txt`, and `SHA256SUMS`.

1. On desktop, configure the local CTranslate2 runner (`TYPOLOGUE_TRANSLATION_RUNNER` + `TYPOLOGUE_TRANSLATION_SCRIPT=resources/scripts/ctranslate2_sentence.py`, or a wrapper executable in your Typologue profile's `translation/` directory).
2. Open Typologue, go to **Resources -> Import**, select the desired `.tar` archive, review its direction and verified size, and restart to activate it.
