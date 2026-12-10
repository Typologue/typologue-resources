# Offline Neural Speech Packs (`SpeechModel`)

Store optional Sherpa-ONNX neural TTS voice packs here, grouped by target language (`ja/`, `en/`, `ko/`).

Each importable `.tar` archive contains a `speech/` directory with `.onnx` weights, lexicon/tokens metadata, `NOTICE.txt`, `LICENSE.txt`, and `SHA256SUMS`. Learners import these archives optionally at runtime via **Resources -> Import** in Typologue; when no neural speech pack is installed, the app falls back to pack recordings or system TTS.
