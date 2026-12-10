# Dedicated Offline Translation Models (`TranslationModel`)

Store optional CTranslate2 + SentencePiece bilingual translation models here, grouped by language direction (for example `ja-en/`, `ja-zh-CN/`, `en-zh-CN/`, `ko-zh-CN/`, `ko-en/`).

Each importable `.tar` archive contains a `translation/` directory with `config.json`, `model.bin`, `source.spm`, `target.spm`, vocabulary JSON files, `NOTICE.txt`, `LICENSE.txt`, and `SHA256SUMS`. Learners import these archives optionally at runtime via **Resources -> Import** in Typologue.
