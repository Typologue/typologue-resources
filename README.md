# Typologue resources

This repository holds all optional, externally loaded language materials, dictionary/corpus recipes, local model weights, and pack build scripts for Typologue. Nothing here is required to build or launch `app`; learners choose and import `.typopack` language packs or models at runtime as needed.

## Directory layout (4 resource kinds -> language / direction)

The top level maps 1-to-1 to the four external resource kinds imported by `app` (`resource_install::Kind`), subdivided by target language or translation direction:

| Top-level directory | App `Kind` | Sub-layout & contents |
| --- | --- | --- |
| `language-packs/` | `LanguagePack` (`.typopack`) | • `definitions/{ja,en,ko,shared}/`: tracked curriculum, grammar, romaji, KanjiVG, literary corpus, fonts, notices<br>• `sources/{ja,en,ko,shared}/`: fetched upstream public dictionary & audio archives (local/cached)<br>• `builds/{multilingual,ja,en,ko}/`: compiled language packs (`starter-r37`, `expanded-r37`, single-language packs) |
| `language-models/` | `LanguageModel` (`.tar` / `.gguf`) | Local quantized LLM weights (`qwen2.5-0.5b/`, `qwen2.5-1.5b/`, `qwen3-4b-instruct-2507/`) |
| `translation-models/` | `TranslationModel` (`.tar`) | Git LFS-tracked INT8 CTranslate2 + SentencePiece models grouped by direction (`ja-en/`, `en-zh-CN/`, `ko-en/`) with `SHA256SUMS` and `README.md` |
| `speech-models/` | `SpeechModel` (`.tar`) | Git LFS-tracked Sherpa-ONNX VITS neural TTS voice packs grouped by language (`en/`, `ko/`) with `SHA256SUMS` and `README.md` |
| `scripts/` | Build & archive tooling | `fetch.py`, `build_pack.py`, `archive_pack.py`, `build_korean_exchange.py`, `build_translation_models.py`, `build_speech_models.py`, `ctranslate2_sentence.py`, and parser modules |
| `.github/workflows/build-packs.yml` | CI & Releases | Runs script unit tests on PR/push; builds verified `.typopack` archives + `SHA256SUMS` and publishes to GitHub Releases on `pack-r*` tags or manual dispatch |

The local `language-packs/sources/`, `language-packs/builds/`, and `language-models/` directories remain Git-ignored for local builds and multi-GB LLM weights, while `translation-models/` and `speech-models/` commit verified, ready-to-import `.tar` archives via Git LFS (configured by wildcard and file-extension rules in `.gitattributes`). The tracked definitions, compiler scripts, source registry, and notices reproduce all language packs and model archives deterministically.

| Data | Source and use |
| --- | --- |
| Japanese reading and grammar | The complete Aozora Bunko editions of *I Am a Cat* and *The Cat Office* supply the long-work fixtures. Text 789 also supplies the separate short Soseki lesson. Irodori Starter Lesson 1 supplies greetings and the Japan Foundation grammar PDF is a teaching reference. Its PDF and recordings are retained in the local source archive. [Aozora source files](language-packs/definitions/ja/corpus/README.md) · [Irodori terms and usage](https://www.irodori.jpf.go.jp/en/faq.html) |
| Japanese and Korean grammar rules | Edition 1 comprises original Typologue rules and localized explanations. Each entry is the evidence locator for its matches. [Typologue Grammar Catalog](language-packs/definitions/shared/curriculum/grammar.json) |
| Pack-distributed grammar | Revision 11 bundles independently versioned catalogs for Japanese token sequences and Korean endings. Entries include stable source locators and original explanations. [Japanese constructions](language-packs/definitions/ja/curriculum/japanese-constructions.json) · [Korean constructions](language-packs/definitions/ko/curriculum/korean-constructions.json) |
| Indexed expressions | Revision 13 includes fixed expressions with exact Japanese and Korean aliases and anchored reading evidence. [Japanese expressions](language-packs/definitions/ja/curriculum/japanese-expressions.json) · [Korean expressions](language-packs/definitions/ko/curriculum/korean-expressions.json) |
| Curriculum assignments | Revision 12 includes original Typologue levels for exact Japanese and Korean senses and constructions. The same format accepts independently sourced exam mappings. [Japanese curriculum](language-packs/definitions/ja/curriculum/japanese-levels.json) · [Korean curriculum](language-packs/definitions/ko/curriculum/korean-levels.json) |
| Japanese vocabulary exam estimates | Revision 22 compiles OpenJLPT's N5 through N1 vocabulary mappings, based on Jonathan Waller's JLPT Resources. The compiler verifies the five pinned CSV files and license and resolves each asserted spelling and reading against the installed JMdict edition. The adapted mapping data is CC BY-SA 4.0. [Pinned OpenJLPT dataset and attribution](https://github.com/evanclan/OpenJLPT/blob/0d1d3410bec90bd4098a7c72de820543cb4f707c/README.md) |
| English reading and grammar | VOA Learning English Level 1 supplies six consecutive beginner dialogues and their original recordings. Project Gutenberg eBook 14070 supplies the historical grammar excerpt. [Dialogue review](#beginner-english-dialogues) · [Samuel Kirkham](https://www.gutenberg.org/ebooks/14070) |
| Japanese to English dictionary | EDRDG JMdict via the fixed jmdict-simplified snapshot. Revision 24 indexes additional readings permitted for each spelling and sense. [JMdict restrictions](https://www.edrdg.org/jmdict/jmdict_dtd_h.html) [EDRDG license](https://www.edrdg.org/edrdg/licence.html) |
| Japanese kanji reference | Pack revision 26 indexes all 13,108 KANJIDIC2 characters from edition 2026-334 in both pack sizes. The compiler verifies the archive SHA-256 and retains each literal character, its accepted stroke count, Japanese on, kun and name readings, and English meanings in source order. [Pinned export](https://github.com/scriptin/jmdict-simplified/releases/tag/3.6.2%2B20261201004531) [KANJIDIC2 fields](https://www.edrdg.org/kanjidic/kanjidic2_dtdh.html) [EDRDG license](https://www.edrdg.org/edrdg/licence.html) |
| Japanese kanji components | The two app frontends bundle the complete first-level visual groupings extracted from KanjiVG r20250816. [Project format](https://kanjivg.tagaini.net/svg-format.html) · [Attribution and license](language-packs/definitions/shared/notices/kanjivg.txt) |
| Japanese to Chinese dictionary | Tomoshi's open Simplified Chinese senses derived from JMdict. Revision 24 applies JMdict reading restrictions when the entry ID, sense ordinal and English glosses match across the two snapshots. [Tomoshi licenses](https://github.com/tomoshi-app/tomoshi-dict-data#licensing) |
| Dictionary sense links | Revision 15 indexes exact JMdict cross-references and antonyms and additional published KRDict relation types. The compiler resolves targets before writing links and keeps the source field positions. [JMdict fields](https://www.edrdg.org/jmdict/jmdict_dtd_h.html) · [KRDict export](https://krdict.korean.go.kr/dicBatchDownload?seq=223) |
| English to Chinese dictionary | ECDICT CSV from a pinned commit under the MIT license. Revision 20 records the part of speech on each labeled gloss line and compatible forms from `exchange`. Revision 32 makes those published forms searchable and keeps exact-spelling pronunciation evidence. [Pinned ECDICT format](https://raw.githubusercontent.com/skywind3000/ECDICT/39cfb9672c0906b63569e0453c2e6abfb9ab182a/README.md) |
| English definitions and lexical relations | Revision 25 indexes Princeton WordNet 3.1 sense keys, glosses, synset members, lexical antonym and derivation pointers, and published morphology exceptions. The compiler checks the SHA-256 of the official archive and copies the release's complete license from the database header. [Princeton WordNet](https://wordnet.princeton.edu/) [Official download directory](https://wordnetcode.princeton.edu/) |
| American English pronunciation | Revision 23 adds the pinned Carnegie Mellon Pronouncing Dictionary pronunciations for installed ECDICT spellings. The compiler checks the published phone symbols and keeps each variant's original stress digits and dictionary line. [CMUdict](https://github.com/cmusphinx/cmudict) · [Pinned license](https://raw.githubusercontent.com/cmusphinx/cmudict/74790861f652b15e4ac49015a90074ad62a27690/LICENSE) |
| Korean dictionary | National Institute of Korean Language Korean Basic Dictionary, November 2026. Korean headwords and textual pronunciations with English, Simplified Chinese and Japanese equivalents and definitions. [Source export](https://krdict.korean.go.kr/download/downloadPopup) · [Text license](https://creativecommons.org/licenses/by-sa/2.0/kr/) · [Rights policy](https://krdict.korean.go.kr/kor/kboardPolicy/copyRightTermsInfo) |
| Parallel sentence pairs | Tatoeba per-language text and link exports. Source IDs and both contributors travel with each stored pair. [Tatoeba exports](https://downloads.tatoeba.org/exports/per_language/) |
| Offline voices | Nitech HTS voice 1.05 with Open JTalk for Japanese and the public-domain dataset-based Piper LJ Speech model for English. The shipped WAV clips are synthetic. [Open JTalk](https://open-jtalk.sourceforge.net/) · [Piper model card](https://huggingface.co/rhasspy/piper-voices/blob/v1.0.0/en/en_US/ljspeech/medium/MODEL_CARD) |
| Japanese romaji rules | Revision 37 embeds the complete standard Japanese IME lenient romaji mapping table (`romaji/japanese-romaji.json`) in both starter and expanded packs so every bundled lesson, complete work, and imported Japanese passage supports full Hepburn, Kunrei-shiki, Nihon-shiki, small-kana, sokuon, moraic N, and loanword digraph variants offline. [Japanese romaji rules](language-packs/definitions/ja/curriculum/japanese-romaji.json) |

The app starter pack contains the selected lessons, editorial one-sentence summaries with reference translations, and an indexed dictionary subset. The current data revision includes passage and summary audio in addition to sentence and word clips. Japanese units carry independent key and reading fields. The topic particle は shows `ha (wa)`, takes the keys `ha`, and its audio reads `wa`. The optional expanded pack keeps the same lesson content and adds full lookup data and the searchable Tatoeba corpus. The compiler records payload hashes and sizes, copies attribution, and validates the waveform files it synthesizes.

Both packs import the same complete works as a separate `works.json` payload. The compiler preserves chapter boundaries, paragraphs, sentences and source ruby, and uses the local Japanese tokenizer for additional readings and typing plans. Release 28 ships work revisions 1, 2 and 3. Earlier saved portions use the exact units of their own revision. Long-work source text, dictionary lookup and portion practice are available offline. The long-work payload has no per-sentence translations or prerecorded narration. Fixture counts and draft format (`typologue-docs: content/design/architecture/runtime-and-language-packs.md#complete-source-works-and-saved-portions`)

## Revision 33 pilot inventory

Starter r33 and expanded r33 carry byte-identical lesson and work text. There are 10 short lessons and two complete works. Each work keeps three compatible revisions so older practice can reopen. The inventory below counts the published current revision of each work once. The local pack manifest records the source and attribution for each item and the five-entry VOA course order. [Curriculum and sequence](language-packs/definitions/shared/curriculum/starter.json) · [Source registry](language-packs/definitions/shared/curriculum/sources.json)

| Material | Scope in r33 | Topic, register and available source evidence |
| --- | --- | --- |
| VOA Learning English, Level 1, Lessons 1–5 | Five beginner English dialogues with 17, 23, 49, 37, and 20 sentence-practice units, in original course order. | Informal American English for introductions, homes, phone directions, everyday objects and household activities. Course transcripts and five publisher conversation MP3s carry VOA credit. [Lesson and recording review](#beginner-english-dialogues) · [Publisher reuse policy](https://learningenglish.voanews.com/p/6861.html) |
| *Welcome!* | An earlier two-unit English introduction exercise with its own saved revision. | A brief greeting and introduction derived from Level 1, Lesson 1. Its original short practice route remains available. [Curriculum](language-packs/definitions/shared/curriculum/starter.json) · [VOA Lesson 1](https://learningenglish.voanews.com/a/lets-learn-english-lesson-one/3111026.html) |
| *English Grammar in Familiar Lectures* | A two-sentence English excerpt. | Historical explanatory prose introducing the book’s definition of grammar. The source records the United States public-domain status. [Gutenberg edition 14070](https://www.gutenberg.org/ebooks/14070) · [Edition terms](https://www.gutenberg.org/policy/license.html) |
| Irodori Starter, Lesson 1 greetings | Two Japanese A1 greetings. | Standard everyday greeting formulae from the Japan Foundation’s classroom material. The pack includes the practice example. The source registry links the publisher’s educational-use terms. [Lesson PDF](https://www.irodori.jpf.go.jp/assets/data/starter/pdf/X_L01.pdf) · [Japan Foundation usage guidance](https://www.irodori.jpf.go.jp/en/faq.html) |
| *I Am a Cat* | A two-sentence introduction lesson and 9,106 sentences over 11 chapters in the current complete work. | Literary first-person narration from Aozora Bunko text 789, based on the Chikuma Bunko edition. The work keeps source readings, while the short lesson adds Chinese and English references. [Edition and notices](language-packs/definitions/ja/corpus/README.md) · [Aozora file terms](https://www.aozora.gr.jp/guide/kijyunn.html) |
| *The Cat Office* | 221 sentences in the current complete work. | Literary Japanese with historical kana spelling from Aozora Bunko text 464, based on the Chikuma Bunko edition. The work retains source readings and supports recurring excerpts. [Edition and notices](language-packs/definitions/ja/corpus/README.md) · [Aozora file terms](https://www.aozora.gr.jp/guide/kijyunn.html) |
| *도서관에 가요* | A four-turn original Korean beginner dialogue. | A greeting and an exchange about going to the library use polite endings. It has Simplified Chinese, English and Japanese references, with synthetic practice speech. [Original curriculum](language-packs/definitions/shared/curriculum/starter.json) |

### Revision 34 Korean library sequence

Pack revision 34 extends the original Korean beginner material to a two-lesson sequence. After *도서관에 가요*, learners can open *책을 빌려요*, a five-turn exchange about asking to borrow a book, showing a library card and returning the book by next Tuesday. The original Korean dialogue, three aligned reference translations and the summary are Typologue-authored material. The second lesson uses polite requests and keeps Dubeolsik shift distinctions. The app can use an installed Korean voice for synthetic playback. The revised curriculum keeps the earlier Korean lesson, its input plan and the five-lesson VOA sequence. [Original curriculum](language-packs/definitions/shared/curriculum/starter.json)

Both published local archives are in `app/.artifacts/pack-archives/r34/` with a verified `SHA256SUMS`. Starter is 155,054,080 bytes with 779 payloads. Expanded is 844,216,320 bytes with 780 payloads. Each contains the same revised `lessons.json`. Older lesson records, complete works, dictionary and translation binaries and the five original VOA MP3s match the corresponding r33 edition. Each fresh build regenerated 729 synthetic WAVs. Pack and course verification (`typologue-docs: content/verification/draft-linux/README.md#korean-library-course-with-r34`)

### Revision 35 VOA location dialogue

Revision 35 adds the sixth VOA Level 1 lesson, *Where Is the Gym?*, after *Where Are You?*. The pack segments the publisher's 23 speaker blocks into 49 practice units with aligned Simplified Chinese references. The new lesson preserves the spoken-part wording, the `D.C.` spelling and the printed clarification ellipsis. Four notes link the original place question and the phrases `across from`, `next to` and `behind` to their exact spans. Stage directions remain part of the publisher's transcript. [Publisher transcript](https://learningenglish.voanews.com/a/lets-learn-english-lesson-6-where-is-the-gym/3225958.html) · [Original audio](https://learningenglish.voanews.com/a/3229512.html) · [Reuse terms](https://learningenglish.voanews.com/p/6861.html)

The publisher's 128 kbps stand-alone recording decodes to 108.017 seconds. An unprompted local recognition run followed the route through the mailroom, lounge, parking garage and rooftop and reached the gym exchange. Recognition varied on speaker names, interjections and several words. The study text uses the publisher's printed conversation. [Dialogue review](#beginner-english-dialogues)

Both verified local archives are under `app/.artifacts/pack-archives/r35/`, with 1,008 starter and 1,009 expanded payloads. Both keep the earlier lesson records, long works and five original VOA recordings. The exact RC9 daemon preserved Lesson 5 when opening each r35 edition and completed the new lesson in a separate session. Both RC9 Linux frontends played the new publisher recording from starter r35 offline. Release verification (`typologue-docs: content/verification/draft-linux/README.md#voa-lesson-6-with-r35`)

### Revision 36 Japanese café sequence

The two original Typologue dialogues *お茶をください* and *持ち帰りでお願いします* follow a customer ordering one hot tea to drink in the café and two iced coffees to take away. Eight sentence units in the first lesson and seven in the second keep the clerk and customer labels separately from the typing text. The polite register includes one-serving and two-serving requests, the clerk's honorific, and choosing takeaway. Both lessons supply authored Japanese summaries and aligned English and Simplified Chinese references. The four editorial grammar notes retain exact source spans. The A1 label records the intended difficulty. [Japanese curriculum](language-packs/definitions/ja/curriculum/ja-cafe-dialogues.json)

Starter r36 has 1,073 verified files and expanded r36 has 1,074. Both contain 65 new synthetic Japanese WAVs and keep the previous lesson records, works and audio byte for byte. To repeat this release, use `build_pack.py --reuse-voices-from` with the matching unpacked r35 edition, and pass `--full` for expanded. The compiler checks each reused WAV against the previous manifest and regenerates clips when lesson content or voice source has changed. The release logs include a changed-file test that verifies reuse fails before copying when the checksum differs. Linux course and pack verification (`typologue-docs: content/verification/draft-linux/README.md#japanese-cafe-course-with-r36`)

### Revision 37 embedded Japanese lenient romaji rules

Pack revision 37 embeds `romaji/japanese-romaji.json` (`kind: "romaji"`, schema version 1, `id: "typologue-japanese-romaji"`, 5,461 bytes, SHA-256 `ba02bb3f30105a73526121bd3d3c3855c6bc8731d6eb7e2a3f1656c797273cc8`) inside both starter and expanded language packs while keeping all 1,073 starter and 1,074 expanded r36 payloads byte-identical. The embedded table covers all 87 single kana plus the prolonged-sound mark (`shi`/`si`/`ci`, `chi`/`ti`, `tsu`/`tu`, `fu`/`hu`, `ji`/`zi`, `ka`/`ca`, `ku`/`cu`/`qu`, `ko`/`co`, `se`/`ce`, `u`/`wu`/`whu`, `x-`/`l-` small kana, `nn`/`xn`/`n'`), over 135 two-kana yoon and loanword digraphs (`sha`/`sya`, `cha`/`tya`/`cya`, `ja`/`jya`/`zya`, `fa`/`fwa`, `ti`/`thi`, `di`/`dhi`, `tu`/`twu`, `du`/`dwu`, `tsa`–`tso`, `va`–`vyo`, `kwa`/`qa`/`qwa`, `wha`–`who`, `ye`), sokuon gemination (`っ` doubling, `t` before `ch`, and explicit `xtsu`/`xtu`/`ltsu`/`ltu`), contextual single-`n` before safe consonants, and compositional digraph spellings (`shixya`, `sixya`, `silya`, `texi`, `fuxa`). [Japanese romaji catalog](language-packs/definitions/ja/curriculum/japanese-romaji.json)

Both verified local archives are in `app/.artifacts/pack-archives/r37/` with a verified `SHA256SUMS`: `typologue-starter-r37.typopack` (1,074 payloads, SHA-256 `e1aaa1e943851f8258a4f41c425980f62d87f640af32de8ce4dcf4d52d575c15`) and `typologue-expanded-r37.typopack` (1,075 payloads, SHA-256 `51a436a65203b0ba87248d0e4c3280901ed5b71b5e97661db514e6cbae40d5af`). Repeat the build with `python3 resources/scripts/build_pack.py --reuse-voices-from resources/packs/starter-r36` (and `--full` for expanded). Embedded Japanese romaji verification (`typologue-docs: content/verification/draft-linux/README.md#embedded-japanese-lenient-romaji-with-r37`)

Note: As of 2026-12-10 (post-RC14), the build output directory was renamed from `app/.artifacts/` to `app/artifacts/` across `.gitignore` and build scripts; historical `r34`–`r37` archive records above retain their original paths as logged at release time.

Current Japanese and Korean material includes tabletop service and library situations, classroom greetings, and Japanese literary passages. More contemporary prose, everyday topics, independently reviewed natural recordings, and learner testing remain open. Curated material acceptance (`typologue-docs: content/design/product/roadmap.md#later-iteration-curated-learning-materials`)

## Reviewed Aozora work readings

The revision 3 editorial inputs contain 72 spans in 70 sentences of *I Am a Cat* and one span in *The Cat Office*. Each entry gives a zero-based sentence ordinal, a zero-based Unicode scalar offset within that sentence, the exact written slice, and its kana. The reading is reviewed in context. For example, 此間 uses `こないだ` before the existing ruby 中（じゅう）, and 者 uses `じゃ` after 瘋癲病（ふうてんびょう）. The Cat Office keeps Miyazawa's spelling 応々 with the contextual reading `おうおう`. [Editorial data](language-packs/definitions/ja/curriculum/aozora-work-readings.json) [Aozora fixtures](language-packs/definitions/ja/corpus/README.md) [Shōgakukan entry for 此間中](https://kotobank.jp/word/%E6%AD%A4%E9%96%93%E4%B8%AD-503365) [Sōseki Project reading for 瘋癲病者](https://sosekiproject.org/iamacat/iamacat09b.html) [Japanese orthography reference for 応々](https://www.rewritography.com/jrga2004.pdf#page=20)

The compiler preserves each source ruby span, including the adjacent 返（ぺん） in 一返. A small っ at the end of a separate unit uses the standard explicit input `xtsu`. When the selected unit contains the next mora as in 一炷（いっしゅ）, it uses the ordinary geminate input `isshu`. Revision 3 leaves zero untyped Han characters or iteration marks across 9,327 sentences in the two works. Native and engine verification (`typologue-docs: content/verification/draft-linux/README.md#reviewed-readings-in-the-complete-works`)

## Kanji components

The app builds use the checked-in [KanjiVG component table](language-packs/definitions/ja/kanji/kanjivg-components.json) independently of the language packs. To reproduce it, download the XML archive from the [pinned release](https://github.com/KanjiVG/kanjivg/releases/tag/r20250816) and run the checksum-verified extractor.

```sh
python3 resources/scripts/kanji_components.py /path/to/kanjivg-20250816.xml.gz
```

## Offline IPA font

Both frontends bundle a shared DejaVu Sans 2.37 subset for pronunciation glyphs. The subset includes IPA, modifier letters, combining marks and the additional Greek and Cyrillic characters used in ECDICT transcriptions. The build stages the font and license with the application. [Font subset](language-packs/definitions/shared/fonts/DejaVuSans-IPA.ttf) · [Upstream release](https://github.com/dejavu-fonts/dejavu-fonts/releases/tag/version_2_37) · [License](language-packs/definitions/shared/fonts/DejaVu-LICENSE.txt)

To reproduce the asset from the upstream release archive, use FontTools 4.60.1. The source `DejaVuSans.ttf` has SHA-256 `7da195a74c55bef988d0d48f9508bd5d849425c1770dba5d7bfc6ce9ed848954`.

```sh
python3 -m fontTools.subset /path/to/dejavu-fonts-ttf-2.37/ttf/DejaVuSans.ttf \
  --unicodes='U+0020-017F,U+0250-036F,U+03B5,U+03B8,U+0439,U+0454,U+04D9,U+1D00-1DFF,U+2011,U+2019' \
  --name-IDs='*' --output-file=resources/fonts/DejaVuSans-IPA.ttf
```

## Prepare the packs

Install the system dependencies in the application setup (`typologue-app: README.md#linux-setup`). Build from the repository root.

```sh
typologue_tools="$HOME/.local/share/typologue"
mkdir -p "$typologue_tools"
/usr/bin/python3 -m venv "$typologue_tools/piper-runtime"
"$typologue_tools/piper-runtime/bin/pip" install 'piper-tts~=1.4.0'
export TYPOLOGUE_PIPER="$typologue_tools/piper-runtime/bin/piper"

python3 resources/scripts/fetch.py
python3 resources/scripts/build_pack.py
python3 resources/scripts/build_pack.py --full
```

The fetcher records URLs, SHA-256 and bytes in `sources/receipts.json`. The Tatoeba export URLs point to the current snapshot and the receipt identifies the locally used bytes. The compiler writes a new output directory and publishes it after all payloads are generated. Use `--output PATH` for a fresh alternative directory. Open JTalk's dictionary defaults to the Debian package location, with `TYPOLOGUE_JTALK_DICT` available to override it.

Revision 6 introduced the pinned November 2026 KRDict text export. The starter includes headwords marked beginner in the source, and the expanded pack includes all ordinary headwords with supported equivalents. Both index the attested Hangul inflections and retain the publisher's headword and sense IDs. Revision 8 added JMdict written forms and verified KRDict near-synonym and antonym links. Revision 9 added KRDict publisher grades. Revision 10 introduced the pinned Lindera 6.2.0 build of IPADIC 2.7.0 and the full upstream notice. The fetcher verifies the archive's SHA-256. The compiler verifies its individual members and packages about 47.5 MB of morphology data. New Japanese article imports use those files locally. Revision 12 added Japanese and Korean level catalogs. Revision 13 added indexed source expressions in both pack sizes. Revision 14 added the Japanese verbal-noun tag for exact JMdict and Tomoshi senses. Revision 15 added JMdict and KRDict sense links. Revision 16 added the Japanese thanks expression and request patterns. Revision 17 adds the revised work readings and retains the first work revisions. If you already have a generated starter directory, compile to a fresh path and use `TYPOLOGUE_BUNDLE_PACK` to stage that release in an application build. Pack build options (`typologue-app: README.md#optional-expanded-pack-and-runtime-overrides`)

Use the archive command to prepare a precompiled format-1 or exchange directory for the Linux app's resource picker. The command verifies every listed payload before creating the file and requires a new output path.

```sh
python3 resources/scripts/archive_pack.py resources/packs/starter typologue-starter.typopack
python3 resources/scripts/archive_pack.py path/to/exchange-pack typologue-exchange.typopack
```

Verify the published grammar catalogs with a compiled archive. The engine regression checks Japanese matches in imported and bundled text, the exact source spans, contextual and saved evidence, and a checkpoint preserved across installation.

```sh
cd app
TYPOLOGUE_GRAMMAR_TEST_ARCHIVE=/absolute/path/to/starter-v11.typopack \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  published_grammar_preserves -- --ignored
```

Revision 31 adds Korean auxiliary forms for desire, plain negation, inability and prohibition. The catalog links the National Institute of Korean Language entries by headword ID, with original explanations in English, Simplified Chinese and Japanese. The Typologue Korean curriculum assigns the constructions to Foundations. The comparison links use the Korean Basic Dictionary and Sejong Korean teacher's guide. [Catalog](language-packs/definitions/ko/curriculum/korean-expressions.json) · [Curriculum](language-packs/definitions/ko/curriculum/korean-levels.json) · [Comparison sources](language-packs/definitions/shared/curriculum/published_grammar_relationships.json)

```sh
cd app
TYPOLOGUE_KOREAN_EXPRESSIONS_TEST_PACK=/absolute/path/to/starter-r31 \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  korean_auxiliaries_keep -- --ignored
```

Prepare an exchange directory with the UTF-8 dictionary dataset, curriculum and declared source assets. Name the top-level manifest `manifest.json` and record the exact byte length and SHA-256 of each asset and of the JSON Lines dataset. The importer compiles the dictionary on the learner's machine. Keep the distributable archive separate from production app bundles. Exchange format and installed database (`typologue-docs: content/design/architecture/storage-and-backup.md#31-published-pack-and-local-installation-formats`)

### Recommended Korean starter

Korean starter exchange revision 1 uses the Korean Basic Dictionary rows and the beginner library dialogue from Typologue starter revision 17. Its source and compiler are in repository commit `8e870e2`. The standalone archive contains 47,379 dictionary lookup rows. Generate the exchange directory and archive from that compiled starter release.

```sh
python3 resources/scripts/build_korean_exchange.py /path/to/starter-r17 korean-starter-exchange
python3 resources/scripts/archive_pack.py korean-starter-exchange typologue-korean-starter-r1.typopack
sha256sum typologue-korean-starter-r1.typopack
```

The 12,267,520-byte archive matches the SHA-256 in the bundled catalog. Distribute the archive separately and choose it with the Korean pack's Import action in Offline resources. Recommended pack metadata (`typologue-app: shared/configs/recommended_packs.json`)

Verify exact sense and constructed grammar assignments against a compiled revision 12 starter directory.

```sh
cd app
TYPOLOGUE_LEVEL_TEST_PACK=/absolute/path/to/starter \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  curriculum_levels_bind -- --ignored
```

Verify the expression indexes, anchored cards and earlier typing plan using a compiled revision-13 archive.

```sh
cd app
TYPOLOGUE_ALIAS_TEST_ARCHIVE=/absolute/path/to/starter-v13.typopack \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  indexed_expressions_keep -- --ignored
```

Verify the request links, saved identity and exact source from a compiled revision-16 starter.

```sh
cd app
TYPOLOGUE_EXPRESSIONS_TEST_PACK=/absolute/path/to/starter \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  published_requests_preserve -- --ignored
```

Run the pinned lexical relationship check against a revision 8 or later pack. It checks Japanese spelling restrictions, Korean inflections, and exact sense links with edition and source field locators. The extended check uses a revision 15 or later pack.

```sh
cd app
TYPOLOGUE_LEXICAL_TEST_PACK="$(realpath ../resources/packs/starter)" \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  pinned_lexical_relations -- --ignored
TYPOLOGUE_LEXICAL_TEST_PACK="$(realpath ../resources/packs/starter)" \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  pinned_extended_lexical_relations -- --ignored
```

Reproduce the revision 10 morphology migration using its compiled archive and the engine's normal resource-install and import operations.

```sh
cd app
TYPOLOGUE_IPADIC_TEST_ARCHIVE=/absolute/path/to/starter-v10.typopack \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  installed_ipadic -- --ignored
```

Verify that an inflected Japanese token resolves to the same source sense in Study, word detail, vocabulary review and earlier IPADIC articles.

```sh
cd app
TYPOLOGUE_IPADIC_TEST_PACK=/absolute/path/to/revision-10-starter \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --lib \
  japanese_inflections -- --ignored
```

## Beginner English dialogues

Revision 18 places the first two VOA Learning English Level 1 conversations in course order under one Discover source. Lesson 1 uses informal American English to meet a neighbor and spell a name. Lesson 2 continues the same scene with a third speaker, questions about where someone is from, and apartment identifiers. Both are scripted for beginners. The earlier two-sentence exercise retains its ID, revision and typing plan. [VOA Lesson 1](https://learningenglish.voanews.com/a/lets-learn-english-lesson-one/3111026.html) · [VOA Lesson 2](https://learningenglish.voanews.com/a/lets-learn-english-lesson-2-hello/3113733.html) · [VOA reuse terms](https://learningenglish.voanews.com/p/6861.html)

Release 29 continues the sequence with Lesson 3. Anna calls her roommate for directions to a supermarket and first reaches the wrong number. The lesson practices polite corrections, telephone self-identification, and numbers in phone numbers and street addresses. It keeps the 49 published sentences in order and preserves the transition to the later scene. The publisher's stage direction sits outside the typing text. [VOA Lesson 3](https://learningenglish.voanews.com/a/lets-learn-english-lesson-3-i-am-here/3126527.html) · [Original conversation recording](https://learningenglish.voanews.com/a/3196079.html)

The pack keeps the published wording and speaker assignments, uses straight English apostrophes, and segments the turns for sentence practice. Comparisons for Lessons 1 and 2 surfaced extra interjections or farewells in the recordings. Read and type the publisher's transcript and use the entire recording for listening. The Chinese references, one-sentence summaries and grammar notes are Typologue study material. Individual sentence, word and summary playback uses synthetic clips. The recorded MP3s travel offline with their original publisher credit and pinned hashes. [Transcripts and notes](language-packs/definitions/en/curriculum/voa-dialogues.json) · [Recording inputs](language-packs/definitions/en/curriculum/recordings.json)

The Lesson 3 MP3 decodes to 120.3 seconds. A local Whisper base.en INT8 comparison on 19 overlapping clips matched the spoken sequence, both phone numbers, the street address, and the later cooking scene. With punctuation, spoken digits and contractions normalized, recognition matched 46 of the 49 printed sentences. The three unmatched sentences were brief interjections. The recognizer returned a contracted apology where the transcript spells it out. The recording review uses these as recognition differences, with the publisher's printed wording as the source for typing. [Lesson 3 conversation and transcript](https://learningenglish.voanews.com/a/lets-learn-english-lesson-3-i-am-here/3126527.html)

Revision 30 continues with Lesson 4. Anna meets Pete and Marsha for coffee and searches her bag for a pen. The scene practices possession, object identification, and questions among friends in informal American English. All 37 practice sentences retain the published speaker assignments and interrupted phrases. The publisher's 89.2-second conversation recording is included with Simplified Chinese references and lesson notes. A local Whisper tiny.en sweep of four overlapping clips recovered each turn in order, including the false starts and the string of objects. Text and speaker names follow the publisher's printed conversation. [Lesson 4 transcript](https://learningenglish.voanews.com/a/lets-learn-english-lesson-4/3168920.html) · [Original conversation recording](https://learningenglish.voanews.com/a/3209933.html)

Revision 33 adds Lesson 5, *Where Are You?*. The visit practices location questions and everyday activities in household rooms. The pack follows the original ten speaker blocks as twenty practice units and adds a Simplified Chinese reference. The stand-alone VOA MP3 decodes to approximately 60.63 seconds and retains its original attribution. An unprompted offline recognition pass corroborates the scene order. A possible extra interjection in the upstairs exchange remains for independent listening review. [VOA course order](https://learningenglish.voanews.com/p/5644.html) · [VOA lesson](https://learningenglish.voanews.com/a/lets-learn-english-lesson-5-where-are-you/3168971.html) · [Original audio object](https://learningenglish.voanews.com/a/3215124.html) · [Reuse terms](https://learningenglish.voanews.com/p/6861.html)

Run the engine regression with a revision 35 starter or expanded pack to check the six-lesson sequence, source grouping, original MP3s, and exact checkpoints before and after reopening. The upgrade fixture reads the older pack of the same edition from `resources/packs/starter` or `resources/packs/expanded`.

```sh
cd app
TYPOLOGUE_DIALOGUE_TEST_PACK=/absolute/path/to/starter-r35 \
  cargo test --locked --manifest-path src-tauri/Cargo.toml --no-default-features --test prototype \
  voa_dialogues -- --ignored
```

## Download and run local models

```sh
typologue_tools="$HOME/.local/share/typologue"
python3 -m venv "$typologue_tools/hf"
"$typologue_tools/hf/bin/pip" install 'huggingface_hub==1.33.0'
python3 resources/scripts/fetch.py --models --hf "$typologue_tools/hf/bin/hf"
python3 resources/scripts/fetch.py --overview-model --hf "$typologue_tools/hf/bin/hf"
```

The model fetcher pins Apache 2.0 Qwen2.5 Instruct GGUF weights at 0.5B and 1.5B parameters. A separate Qwen2.5 0.5B safetensors snapshot supports the vLLM CPU experiment. The overview-model option fetches the Qwen3 4B Instruct 2507 Q4_K_M candidate and verifies its recorded SHA-256. [Qwen2.5 GGUF model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) · [Qwen3 model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)

```sh
typologue_engines="$HOME/.local/share/typologue/engines"
mkdir -p "$typologue_engines"
git clone --depth 1 --branch v1.1.1 https://github.com/ggml-org/llama.cpp.git "$typologue_engines/llama.cpp"
cmake -S "$typologue_engines/llama.cpp" -B "$typologue_engines/llama-build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
cmake --build "$typologue_engines/llama-build" --parallel 2 --target llama-completion llama-bench
```

The app uses the local Linux executable in CPU mode with bounded generation. The Linux companion packaging script accepts `0.5b`, `1.5b`, or `4b` and copies the selected weights and their license into a separate archive. Companion setup (`typologue-app: README.md#linux-local-inference-companion`) · Draft inference evaluation (`typologue-docs: content/design/architecture/runtime-and-language-packs.md#linux-inference-evaluation`)

The revision 7 curriculum includes an original Korean beginner dialogue with Chinese, English, and Japanese reference text. Its recording controls use the installed system voice when one is available.
