# Offline Neural Speech Packs (`SpeechModel`)

This directory stores ready-to-import, checksum-verified Sherpa-ONNX VITS neural TTS voice archives tracked via Git LFS (`*.tar`), grouped by target language. Each `.tar` archive is directly importable in Typologue via **Resources -> Import** on desktop (Sherpa-ONNX v1.12.20 CLI) and mobile builds linked with Sherpa-ONNX. When no neural speech pack is installed for a language, Typologue falls back to packaged recordings or system TTS.

## Included Git LFS Archives

| Language | Archive (Git LFS) | Upstream Model & Frontend | License | Size | Archive SHA-256 | `model.onnx` SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- |
| `en` | `en/sherpa-vits-vctk-en.tar` | [Sherpa-ONNX `vits-vctk` (INT8)](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-vctk.tar.bz2), lexicon frontend | CC-BY-4.0 (VCTK) / MPL-2.0 (Coqui) / Apache-2.0 (Sherpa-ONNX) | 76,584,960 B | `0d6ca29e5e5fc697e19dc2f8df486bb81aed476d8933c1456feed46b479ee457` | `1981e43d4aee9a28398fd3cfe52b5cac41dd94fe0b1796e4465a0f658c1f7446` |
| `ko` | `ko/sherpa-vits-mimic3-kss-ko.tar` | [Sherpa-ONNX `vits-mimic3-ko_KO-kss_low`](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-mimic3-ko_KO-kss_low.tar.bz2), bounded `espeak-ng-data` frontend | Mimic 3 KSS Voice License + GPL-3.0 (`espeak-ng-data`) | 63,713,280 B | `75e18b731c27315f0223c844e67941d3e91f6023c0b097ca65966e259596581c` | `552af73776a1c2a705d828e1435592419eb42b1de9cc2bcb3bb5bcf6efb90cd9` |
| `ja` | *(No VITS release yet)* | Pack synthesis uses Open JTalk (`nitech_jp_atr503_m001`); Kokoro-82M v1.0 uint8 ONNX (`jf_alpha` + Open JTalk) passed recognition audition but uses a non-VITS frontend | — | — | — | — |

## Downloading via Git LFS

Clone this repository with Git LFS enabled, or pull the archives explicitly:

```sh
git lfs pull --include="speech-models/**/*.tar"
sha256sum -c speech-models/en/SHA256SUMS
sha256sum -c speech-models/ko/SHA256SUMS
```

## Reproducing from Upstream Releases

Run `scripts/build_speech_models.py` to download the pinned Sherpa-ONNX upstream tarballs and license texts, verify their SHA-256 digests, extract the bounded payloads required by Typologue, and build deterministic `ustar` `.tar` archives:

```sh
python3 scripts/build_speech_models.py
```

Pass `--only en` or `--only ko` to rebuild a single language voice.

## Archive Format and Importing into Typologue

Each `.tar` archive (`ustar` format) contains a top-level `speech/` directory with:

- Lexicon-based voices (`en`): `model.onnx`, `tokens.txt`, `lexicon.txt`, `NOTICE.txt`, `LICENSE.txt`, and `SHA256SUMS`.
- eSpeak-based Korean voice (`ko`): `model.onnx`, `tokens.txt`, `NOTICE.txt`, `LICENSE.txt`, `SHA256SUMS`, and the bounded `espeak-ng-data/` files (`LICENSE.txt`, `phondata`, `phonindex`, `phontab`, `intonations`, `ko_dict`, `en_dict`, `lang/ko`).

1. On desktop, download the [Sherpa-ONNX v1.12.20 shared runtime](https://github.com/k2-fsa/sherpa-onnx/releases/tag/v1.12.20) for your OS and set `TYPOLOGUE_SHERPA_TTS` to `sherpa-onnx-offline-tts` (or place it under your Typologue data directory's `speech/` folder).
2. Open Typologue, go to **Resources -> Import**, select the `.tar` archive, preview the synthesized sample, and restart to activate it.
