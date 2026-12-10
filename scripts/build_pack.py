#!/usr/bin/env python3
"""Build per-language Typologue Language Packs and Corpus Packs from local sources."""

import argparse
import bz2
from collections import defaultdict
from contextlib import closing
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
import wave

import cmudict
import ipadic
import kanjidic2
import krdict
import openjlpt
import wordnet
from lexical_relations import Relations, jmdict_form_readings, jmdict_forms
from structure_works import cached_works

ROOT = Path(__file__).resolve().parents[1]
PACKS_ROOT = ROOT / "language-packs"
DEFS = PACKS_ROOT / "definitions"
RAW = PACKS_ROOT / "sources"
RAW_JA = RAW / "ja"
RAW_EN = RAW / "en"
RAW_KO = RAW / "ko"
RAW_SHARED = RAW / "shared"

PACK_REVISION = 38
SUPPORTED_LANGUAGES = ("ja", "en", "ko")
SUPPORTED_KINDS = ("language", "corpus")

LANGUAGE_CATALOGS = {
    "ja": {
        "grammar": (
            ("ja/curriculum/japanese-constructions.json", "japanese-constructions.json"),
            ("ja/curriculum/japanese-expressions.json", "japanese-expressions.json"),
        ),
        "classification": (
            ("ja/curriculum/japanese-levels.json", "japanese-levels.json"),
        ),
        "romaji": (
            ("ja/curriculum/japanese-romaji.json", "japanese-romaji.json"),
        ),
    },
    "en": {},
    "ko": {
        "grammar": (
            ("ko/curriculum/korean-constructions.json", "korean-constructions.json"),
            ("ko/curriculum/korean-expressions.json", "korean-expressions.json"),
        ),
        "classification": (
            ("ko/curriculum/korean-levels.json", "korean-levels.json"),
        ),
    },
}

TRANSLATION_PAIRS_BY_LANG = {
    "ja": [("jpn", "eng"), ("jpn", "cmn")],
    "en": [("eng", "cmn")],
    "ko": [],
}

TAGS = {"jpn": "ja", "eng": "en", "cmn": "zh-CN"}

SCHEMA = """
CREATE TABLE senses (
  target TEXT NOT NULL, reference TEXT NOT NULL,
  search TEXT NOT NULL, headword TEXT NOT NULL, reading TEXT NOT NULL,
  gloss TEXT NOT NULL, source TEXT NOT NULL, entry TEXT NOT NULL,
  rank INTEGER NOT NULL
);
CREATE TABLE classification_editions (
  source TEXT PRIMARY KEY, edition TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE classification_groups (
  id INTEGER PRIMARY KEY, tags TEXT, publisher_tags TEXT,
  CHECK (tags IS NOT NULL OR publisher_tags IS NOT NULL)
);
CREATE UNIQUE INDEX classification_group_payloads
  ON classification_groups(ifnull(tags, ''), ifnull(publisher_tags, ''));
CREATE TABLE sense_classifications (
  source TEXT REFERENCES classification_editions(source), entry TEXT,
  group_id INTEGER NOT NULL REFERENCES classification_groups(id),
  PRIMARY KEY (source, entry)
) WITHOUT ROWID;
CREATE TABLE track_classifications (
  target TEXT NOT NULL, reference TEXT NOT NULL,
  group_id INTEGER NOT NULL REFERENCES classification_groups(id),
  PRIMARY KEY (target, reference, group_id)
) WITHOUT ROWID;
CREATE TABLE ecdict_exam_tags (
  headword TEXT PRIMARY KEY, tags TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE jlpt_exam_terms (
  entry TEXT NOT NULL, headword TEXT NOT NULL, reading TEXT NOT NULL,
  level TEXT NOT NULL, source_entry TEXT NOT NULL,
  PRIMARY KEY (entry, headword, reading, level)
) WITHOUT ROWID;
CREATE TABLE cmudict_pronunciations (
  headword TEXT NOT NULL, line INTEGER NOT NULL, source_entry TEXT NOT NULL, phones TEXT NOT NULL,
  PRIMARY KEY (headword, line)
) WITHOUT ROWID;
CREATE TABLE japanese_sense_readings (
  source TEXT NOT NULL, entry TEXT NOT NULL, headword TEXT NOT NULL,
  alternates TEXT NOT NULL,
  PRIMARY KEY (source, entry, headword)
) WITHOUT ROWID;
CREATE TABLE kanjidic_characters (
  character TEXT PRIMARY KEY, data TEXT NOT NULL
) WITHOUT ROWID;
"""
INDEX = "CREATE INDEX IF NOT EXISTS senses_lookup ON senses(target, reference, search, rank, entry);"
SENSE = "INSERT INTO senses VALUES (?,?,?,?,?,?,?,?,?)"
PARTS_OF_SPEECH = {
    **dict.fromkeys(("n", "n-pr", "n-pref", "n-suf", "adj-no"), "noun"),
    "vs": "verbalNoun",
    **dict.fromkeys(("adj-i", "adj-ix", "adj-na", "adj-f", "adj-ku", "adj-nari", "adj-pn", "adj-shiku", "adj-t"), "adjective"),
    **dict.fromkeys(("adv", "adv-to"), "adverb"),
    **dict.fromkeys(("v-unspec", "vi", "vt", "vk", "vn", "vr", "vs-c", "vs-i", "vs-s", "vz"), "verb"),
    **dict.fromkeys(("aux", "aux-adj", "aux-v"), "auxiliary"),
    "conj": "conjunction", "cop": "copula", "ctr": "counter", "int": "interjection",
    "num": "numeral", "pn": "pronoun", "prt": "particle",
}
ENTITIES = {
    "place": "placeName", "person": "personName", "given": "personName", "surname": "personName",
    "company": "organizationName", "organization": "organizationName",
    "product": "productName", "work": "workTitle",
}
LEXICAL = {"abbr": "abbreviation", "on-mim": "soundSymbolic"}
ECDICT_PARTS = {
    "a.": "adjective", "adj.": "adjective", "adv.": "adverb", "art.": "article",
    "aux.": "auxiliary", "conj.": "conjunction", "int.": "interjection",
    "interj.": "interjection", "n.": "noun", "num.": "numeral", "pl.": "noun",
    "prep.": "preposition", "pron.": "pronoun", "v.": "verb", "vi.": "verb", "vt.": "verb",
}
ECDICT_INFLECTIONS = {
    "3": "verb", "d": "verb", "i": "verb", "p": "verb",
    "r": "adjective", "s": "noun", "t": "adjective",
}
ECDICT_INFLECTION_RANK = 1 << 20
ECDICT_LABEL = re.compile(r"[a-z]+\.")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pack_id_for(lang, kind):
    prefix = "lang" if kind == "language" else "corpus"
    return f"typologue-{prefix}-{lang}"


def default_output_for(lang, kind):
    return PACKS_ROOT / "builds" / lang / pack_id_for(lang, kind)


def collect_sources(all_sources, needed_ids):
    selected = {}
    queue = list(needed_ids)
    while queue:
        source_id = queue.pop()
        if not source_id or source_id in selected:
            continue
        if source_id not in all_sources:
            raise KeyError(f"unknown source id: {source_id}")
        entry = all_sources[source_id]
        selected[source_id] = entry
        group = entry.get("discoverGroup")
        if group and group not in selected:
            queue.append(group)
    return dict(sorted(selected.items()))


def load_language_curriculum(lang):
    data = read_json(DEFS / lang / "curriculum/lessons.json")
    lessons = list(data["lessons"])
    if lang == "en":
        lessons[:0] = read_json(DEFS / "en/curriculum/voa-dialogues.json")
        for lesson in lessons:
            for sentence in lesson["sentences"]:
                sentence["units"] = english_units(sentence["text"])
    elif lang == "ja":
        lessons.extend(read_json(DEFS / "ja/curriculum/ja-cafe-dialogues.json"))
    return {
        "tracks": data["tracks"],
        "lessonSequences": data.get("lessonSequences", []),
        "lessons": lessons,
    }


def english_units(text):
    units = []
    for text_part in re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?|[^A-Za-z0-9]", text):
        unit = {"text": text_part}
        if text_part.isascii() and (text_part.isspace() or text_part[0].isalnum()):
            unit["keys"] = [text_part.lower()]
        units.append(unit)
    return units


def read_jmdict():
    with tarfile.open(RAW_JA / "jmdict.tgz") as archive:
        member, = [entry for entry in archive.getmembers() if entry.isfile() and entry.name.endswith(".json")]
        return json.load(archive.extractfile(member))


def part_of_speech(code):
    if code is not None and re.fullmatch(r"v[1245][a-z]*(?:-[a-z]+)?", code):
        return "verb"
    return PARTS_OF_SPEECH.get(code)


def sense_tags(parts, misc, origins=(), codes=None):
    def code(tag):
        return tag if codes is None else codes.get(tag)

    tags = []
    for axis, source_tags, value_for in (
        ("partOfSpeech", parts, part_of_speech),
        ("entity", misc, ENTITIES.get),
        ("lexical", misc, LEXICAL.get),
    ):
        for tag in source_tags:
            value = value_for(code(tag))
            if value is not None:
                tags.append({"axis": axis, "value": value, "sourceTag": tag})
    for origin in origins:
        language = origin["lang"]
        if origin["full"] and not origin["wasei"] and language and language not in {"jpn", "und"}:
            tags.append({"axis": "lexical", "value": "foreignOrigin", "sourceTag": f"lsource:{language}"})
    return list({tuple(tag.values()): tag for tag in tags}.values())


def jmdict_rows(wanted, data, add_tags, add_readings, relations):
    for word in data["words"]:
        common = {form["text"]: form["common"] for form in word["kanji"] + word["kana"]}
        if wanted is not None and wanted.isdisjoint(common):
            continue
        for index, sense in enumerate(word["sense"], 1):
            gloss = "; ".join(item["text"] for item in sense["gloss"] if item["lang"] == "eng")
            if not gloss:
                continue
            entry = f"{word['id']}:{index}"
            retained = set()
            for text, readings, _, _ in jmdict_form_readings(word, sense):
                if text in retained or (wanted is not None and text not in wanted):
                    continue
                retained.add(text)
                add_readings("jmdict", entry, text, readings)
                yield ("ja", "en", text.lower(), text, readings[0], gloss, "jmdict", entry, 0 if common[text] else 1)
            if retained:
                tags = sense_tags(sense["partOfSpeech"], sense["misc"], sense["languageSource"])
                add_tags("jmdict", entry, tags)
                alternate_forms = jmdict_forms(word, sense)
                if len(alternate_forms) > 1:
                    relations.forms("jmdict", entry, alternate_forms)
                relations.jmdict_references(entry, sense)


def tomoshi_form_readings(word, source, source_sense):
    kana = {form["text"]: form["restricted_to"] for form in word["kana"]}
    kanji = {form["text"] for form in word["kanji"]}
    if source_sense is not None:
        for spelling, readings, field, _ in jmdict_form_readings(source, source_sense):
            if spelling not in (kana if field == "kana" else kanji):
                continue
            shared = tuple(reading for reading in readings if reading in kana
                           and (field == "kana" or not kana[reading] or spelling in kana[reading]))
            if shared:
                yield spelling, shared
        return
    for spelling in sorted(kanji):
        reading = next((form for form, restrictions in kana.items()
                        if restrictions and spelling in restrictions), None)
        if reading is None:
            reading = next((form for form, restrictions in kana.items() if not restrictions), None)
        if reading is not None:
            yield spelling, (reading,)
    for spelling in kana:
        yield spelling, (spelling,)


def tomoshi_rows(database, wanted, jmdict, codes, add_tags, add_readings, editions):
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        exported_at, = db.execute("SELECT value FROM meta WHERE key = 'exported_at'").fetchone()
        editions.append(("tomoshi", f"Export {exported_at[:10]}"))
        corpus = db.execute(
            "SELECT entries.id, entries.is_common, entries.data, zh_defs.data "
            "FROM entries JOIN zh_defs ON entries.id = zh_defs.entry_id WHERE zh_defs.locale = 'zh-CN'"
        )
        for entry, common, data, localized in corpus:
            word = json.loads(data)
            localized_senses = json.loads(localized)["senses"]
            forms = {form["text"] for form in word["kanji"] + word["kana"]}
            if wanted is not None:
                forms &= wanted
            if not forms:
                continue
            source = jmdict.get(str(entry))
            for index, sense in localized_senses.items():
                ordinal = int(index)
                gloss = "; ".join(item["text"] for item in sense.get("glosses", []))
                if not gloss or not 0 <= ordinal < len(word["senses"]):
                    continue
                original = word["senses"][ordinal]
                source_sense = None
                if source is not None and ordinal < len(source["sense"]):
                    original_gloss = [item["text"] for item in original["glosses"] if item["lang"] == "eng"]
                    counterpart = source["sense"][ordinal]
                    if original_gloss and original_gloss == [item["text"] for item in counterpart["gloss"] if item["lang"] == "eng"]:
                        source_sense = counterpart
                identity = f"{entry}:{ordinal + 1}"
                retained = set()
                for text, readings in tomoshi_form_readings(word, source, source_sense):
                    if text not in forms or text in retained:
                        continue
                    retained.add(text)
                    add_readings("tomoshi", identity, text, readings)
                    yield ("ja", "zh-CN", text.lower(), text, readings[0], gloss, "tomoshi", identity, 0 if common else 1)
                if retained:
                    tags = sense_tags(original.get("pos") or (), original.get("misc") or (), codes=codes)
                    add_tags("tomoshi", identity, tags)


def ecdict_tags(gloss):
    tags = []
    rest = gloss.lstrip()
    while match := ECDICT_LABEL.match(rest):
        label = match[0]
        if label in ECDICT_PARTS:
            tag = {"axis": "partOfSpeech", "value": ECDICT_PARTS[label], "sourceTag": label}
        elif label == "abbr.":
            tag = {"axis": "lexical", "value": "abbreviation", "sourceTag": label}
        else:
            break
        if tag not in tags:
            tags.append(tag)
        rest = rest[match.end():].lstrip(" \t,/")
    return tags


def ecdict_forms(word, exchange, parts):
    forms = [{"kind": "alternateForm", "form": word, "field": "word", "locator": "word"}]
    seen = {word.lower()}
    for ordinal, item in enumerate(exchange.split("/"), 1):
        key, separator, form = item.partition(":")
        if not separator or ECDICT_INFLECTIONS.get(key) not in parts:
            continue
        if (not form or form.strip() != form or not form.isprintable()
                or len(form.encode("utf-8")) > 512 or form.lower() in seen):
            continue
        forms.append({"kind": "inflection", "form": form, "field": "exchange", "locator": f"exchange[{ordinal}]"})
        seen.add(form.lower())
    return forms


def ecdict_rows(wanted, add_tags, add_exams, relations):
    exams = read_json(DEFS / "en/curriculum/ecdict-exams.json")["levels"]
    with (RAW_EN / "ecdict.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            word = row["word"]
            if wanted is not None and word.lower() not in wanted:
                continue
            terms = row["translation"].replace("\\n", "\n").splitlines()
            exam_tags = sorted(set(row["tag"].split()) & exams.keys())
            if exam_tags and any(terms):
                add_exams(word, exam_tags)
            for index, gloss in enumerate(terms):
                if not gloss:
                    continue
                entry = f"{word}:{index + 1}"
                tags = ecdict_tags(gloss)
                add_tags("ecdict", entry, tags)
                yield ("en", "zh-CN", word.lower(), word, row["phonetic"], gloss, "ecdict", entry, index)
                parts = {tag["value"] for tag in tags if tag["axis"] == "partOfSpeech"}
                if not parts or not row["exchange"]:
                    continue
                forms = ecdict_forms(word, row["exchange"], parts)
                if len(forms) <= 1:
                    continue
                relations.forms("ecdict", entry, forms)
                for inflection in forms[1:]:
                    yield ("en", "zh-CN", inflection["form"].lower(), word, "", gloss,
                           "ecdict", entry, ECDICT_INFLECTION_RANK + index)


def write_language_dictionary(path, lang, tomoshi=None):
    classifications = []
    groups = {}
    relations = Relations()
    editions = []

    def add_tags(source, entry, tags, publisher_tags=()):
        if tags or publisher_tags:
            payloads = tuple(json.dumps(values, separators=(",", ":")) if values else None
                             for values in (tags, publisher_tags))
            group_id = groups.setdefault(payloads, len(groups) + 1)
            classifications.append((source, entry, group_id))

    with closing(sqlite3.connect(path)) as db, db:
        def add_readings(source, entry, headword, readings):
            if len(readings) > 1:
                db.execute("INSERT INTO japanese_sense_readings VALUES (?, ?, ?, ?)",
                           (source, entry, headword, json.dumps(readings[1:], ensure_ascii=False, separators=(",", ":"))))

        def add_exams(word, tags):
            db.execute("INSERT INTO ecdict_exam_tags VALUES (?, ?)",
                       (word, json.dumps(tags, separators=(",", ":"))))

        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)

        if lang == "ja":
            jmdict = read_jmdict()
            codes = {description: code for code, description in jmdict["tags"].items()}
            editions.extend([
                ("jmdict", f"JMdict {jmdict['dictDate']}"),
                ("openjlpt", openjlpt.EDITION),
                (kanjidic2.SOURCE, kanjidic2.EDITION),
            ])
            db.executemany(SENSE, jmdict_rows(None, jmdict, add_tags, add_readings, relations))
            relations.resolve_jmdict(db, jmdict["words"])
            japanese_entries = {str(word["id"]): word for word in jmdict["words"]}
            db.executemany(SENSE, tomoshi_rows(tomoshi, None, japanese_entries, codes, add_tags, add_readings, editions))
            del japanese_entries
            del jmdict
            db.executescript(INDEX)
            openjlpt.write_terms(db, RAW_JA)
            kanjidic2.write_characters(db, RAW_JA)
        elif lang == "en":
            ecdict_commit = read_json(DEFS / "shared/curriculum/sources.json")["ecdict"]["url"].rsplit("/", 1)[-1]
            editions.extend([
                ("ecdict", f"ECDICT {ecdict_commit[:12]}"),
                ("cmudict", cmudict.EDITION),
                ("wordnet", wordnet.EDITION),
            ])
            db.executemany(SENSE, ecdict_rows(None, add_tags, add_exams, relations))
            wordnet.write(db, RAW_EN / wordnet.ARCHIVE, None, add_tags)
            db.executescript(INDEX)
            cmudict.write_pronunciations(db, RAW_EN)
        elif lang == "ko":
            editions.append(("krdict", krdict.EDITION))
            db.executemany(SENSE, krdict.rows(RAW_KO / krdict.ARCHIVE, True, add_tags, relations))
            db.executescript(INDEX)
        else:
            raise ValueError(f"unsupported language: {lang}")

        db.executemany("INSERT INTO classification_editions VALUES (?, ?)", editions)
        db.executemany("INSERT INTO classification_groups (id, tags, publisher_tags) VALUES (?, ?, ?)",
                       ((group_id, *payloads) for payloads, group_id in groups.items()))
        db.executemany("INSERT INTO sense_classifications VALUES (?, ?, ?)", classifications)
        db.execute("""INSERT INTO track_classifications
                      SELECT DISTINCT sense.target, sense.reference, metadata.group_id
                      FROM senses AS sense JOIN sense_classifications AS metadata USING (source, entry)""")
        relations.write(db)
        db.execute("PRAGMA user_version = 12")
        for language, reference, count in db.execute("SELECT target, reference, count(*) FROM senses GROUP BY target, reference"):
            print(f"[{lang}] Dictionary {language}/{reference}: {count} senses")


def bzip_rows(name):
    with bz2.open(RAW_SHARED / name, "rt", encoding="utf-8") as stream:
        yield from csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)


def write_language_translations(path, lang):
    pairs = TRANSLATION_PAIRS_BY_LANG.get(lang, [])
    if not pairs:
        return False
    needed = defaultdict(set)
    for target, reference in pairs:
        for primary, related in bzip_rows(f"{target}-{reference}.tsv.bz2"):
            needed[target].add(int(primary))
            needed[reference].add(int(related))
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE sentences (id INTEGER PRIMARY KEY, language TEXT NOT NULL, text TEXT NOT NULL, contributor TEXT NOT NULL);
        CREATE TABLE links (target_id INTEGER NOT NULL REFERENCES sentences(id), reference_id INTEGER NOT NULL REFERENCES sentences(id), PRIMARY KEY(target_id, reference_id));
        CREATE INDEX sentence_lookup ON sentences(language, text);
        PRAGMA foreign_keys = ON;
        PRAGMA user_version = 1;
        """)
        for code, identifiers in needed.items():
            db.executemany(
                "INSERT INTO sentences VALUES (?,?,?,?)",
                ((int(row[0]), TAGS[code], row[2], row[3]) for row in bzip_rows(f"{code}_sentences.tsv.bz2")
                 if len(row) >= 4 and int(row[0]) in identifiers),
            )
        for target, reference in pairs:
            db.executemany(
                "INSERT OR IGNORE INTO links SELECT ?,? WHERE EXISTS (SELECT 1 FROM sentences WHERE id=?) AND EXISTS (SELECT 1 FROM sentences WHERE id=?)",
                ((int(a), int(b), int(a), int(b)) for a, b in bzip_rows(f"{target}-{reference}.tsv.bz2")),
            )
        print(f"[{lang}] Translation database: {db.execute('SELECT count(*) FROM links').fetchone()[0]} links")
    return True


def copy_previous_voice(pack, previous, source, path, relative):
    if previous is None or previous.get("source") != source:
        return False
    with (pack / relative).open("rb") as original:
        if hashlib.file_digest(original, "sha256").hexdigest() != previous["sha256"]:
            raise ValueError(f"SHA-256 mismatch for prior voice {relative}")
        original.seek(0)
        with path.open("wb") as destination:
            shutil.copyfileobj(original, destination)
    return True


def write_voices(destination, lessons, japanese_voice, piper, reuse_pack=None):
    dictionary = os.environ.get("TYPOLOGUE_JTALK_DICT", "/var/lib/mecab/dic/open-jtalk/naist-jdic")
    model = RAW_EN / "piper/ljspeech-en_US-ljspeech-medium.onnx"
    previous_lessons, previous_voices = {}, {}
    if reuse_pack and (reuse_pack / "lessons.json").is_file() and (reuse_pack / "manifest.json").is_file():
        previous_lessons = {lesson["id"]: lesson for lesson in read_json(reuse_pack / "lessons.json")}
        previous_voices = {entry["path"]: entry for entry in read_json(reuse_pack / "manifest.json")["files"]
                           if entry["kind"] == "voice"}
    sources = {}
    for lesson in lessons:
        if lesson["target"] not in {"ja", "en"}:
            continue
        directory = destination / "voice" / lesson["id"]
        directory.mkdir(parents=True)
        clips = {"summary": lesson["summary"]["text"],
                 "passage": " ".join(sentence["text"] for sentence in lesson["sentences"])}
        for index, sentence in enumerate(lesson["sentences"]):
            clips[f"{index}-sentence"] = sentence["text"]
            clips.update((f"{index}-{i}", unit["text"]) for i, unit in enumerate(sentence["units"])
                         if unit.get("keys") and unit["text"].strip())
        for name, text in clips.items():
            path = directory / f"{name}.wav"
            relative = path.relative_to(destination).as_posix()
            if lesson["target"] == "ja":
                if text == "\u306f":
                    text = "\u308f"
                command = ["open_jtalk", "-x", dictionary, "-m", str(japanese_voice), "-ow", str(path)]
                source = "ntt"
            else:
                command = [piper, "--model", str(model), "--output_file", str(path)]
                source = "piper"
            reused = (previous_lessons.get(lesson["id"]) == lesson
                      and copy_previous_voice(reuse_pack, previous_voices.get(relative), source, path, relative))
            if not reused:
                subprocess.run(command, input=text + "\n", text=True, check=True)
            with wave.open(str(path), "rb") as file:
                if file.getnframes() == 0 or file.getsampwidth() != 2:
                    raise ValueError(f"invalid voice output {path.name}")
            sources[relative] = source
    lessons_by_id = {lesson["id"]: lesson for lesson in lessons}
    for lesson_id, recording in read_json(DEFS / "en/curriculum/recordings.json").items():
        if lesson_id not in lessons_by_id:
            continue
        original = RAW_EN / recording["file"]
        with original.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != recording["sha256"]:
                raise ValueError(f"SHA-256 mismatch for {original}")
        path = f"voice/{lesson_id}/passage.mp3"
        shutil.copyfile(original, destination / path)
        sources[path] = lessons_by_id[lesson_id]["source"]
    return sources


def extract_one(archive_path, destination, suffix):
    with tarfile.open(archive_path) as archive:
        member, = [entry for entry in archive.getmembers() if entry.isfile() and entry.name.endswith(suffix)]
        with archive.extractfile(member) as content, destination.open("wb") as output:
            shutil.copyfileobj(content, output)


def finalize_manifest(destination, pack_id, pack_kind, lang, tracks, sources, kinds, voices, morphology, catalogs, lesson_sequences):
    files = []
    for file in sorted(destination.rglob("*")):
        if file.is_file():
            path = file.relative_to(destination).as_posix()
            kind = kinds.get(path, "voice" if path in voices else "notice")
            with file.open("rb") as stream:
                item = {
                    "path": path,
                    "kind": kind,
                    "bytes": file.stat().st_size,
                    "sha256": hashlib.file_digest(stream, "sha256").hexdigest(),
                }
            if path in voices:
                item["source"] = voices[path]
            elif path in morphology:
                item["source"] = ipadic.SOURCE
            elif path in catalogs:
                item["source"] = catalogs[path][1]
            files.append(item)
    manifest = {
        "schemaVersion": 1,
        "id": pack_id,
        "packKind": pack_kind,
        "language": lang,
        "revision": PACK_REVISION,
        "tracks": tracks,
        "sources": sources,
        "files": files,
    }
    if lesson_sequences:
        manifest["lessonSequences"] = lesson_sequences
    write_json(destination / "manifest.json", manifest)
    return files


def build_language_pack(lang, output, source_registry):
    if lang == "ja":
        openjlpt.verify_inputs(RAW_JA)
    elif lang == "en":
        cmudict.verify_inputs(RAW_EN)
    curriculum_meta = read_json(DEFS / lang / "curriculum/lessons.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".typologue-lang-{lang}-", dir=output.parent) as staging:
        temp = Path(staging)
        destination = temp / "pack"
        destination.mkdir()

        tomoshi = None
        if lang == "ja":
            tomoshi = RAW_JA / "tomoshi.db"
            if not tomoshi.is_file():
                tomoshi = temp / "tomoshi.db"
                subprocess.run(["zstd", "-dq", RAW_JA / "tomoshi.db.zst", "-o", tomoshi], check=True)

        write_language_dictionary(destination / "dictionary.sqlite3", lang, tomoshi=tomoshi)
        has_translations = write_language_translations(destination / "translations.sqlite3", lang)

        morphology = ipadic.stage(RAW_JA / ipadic.ARCHIVE, destination) if lang == "ja" else {}
        catalogs = {}
        needed_sources = set()
        for kind, entries in LANGUAGE_CATALOGS.get(lang, {}).items():
            (destination / kind).mkdir()
            for source_rel, filename in entries:
                source = DEFS / source_rel
                relative = f"{kind}/{filename}"
                shutil.copyfile(source, destination / relative)
                source_id = read_json(source)["id"]
                catalogs[relative] = (kind, source_id)
                needed_sources.add(source_id)

        notices = destination / "notices"
        notices.mkdir()
        shutil.copyfile(DEFS / "shared/notices/attribution.txt", notices / "attribution.txt")
        if lang == "ja":
            shutil.copyfile(RAW_JA / "openjlpt/LICENSE", notices / "openjlpt-license.txt")
            needed_sources.update(["ipadic", "jmdict", "tomoshi", "kanjidic2", "openjlpt", "tatoeba", "irodori"])
        elif lang == "en":
            shutil.copyfile(RAW_EN / "ecdict-license.txt", notices / "ecdict-license.txt")
            shutil.copyfile(RAW_EN / "cmudict/LICENSE", notices / "cmudict-license.txt")
            wordnet.write_notice(RAW_EN / wordnet.ARCHIVE, notices / "wordnet-license.txt")
            needed_sources.update(["ecdict", "wordnet", "cmudict", "tatoeba"])
        elif lang == "ko":
            needed_sources.add("krdict")

        kinds = {
            "dictionary.sqlite3": "dictionary",
            **({"translations.sqlite3": "translations"} if has_translations else {}),
            **dict.fromkeys(morphology, "morphology"),
            **{path: metadata[0] for path, metadata in catalogs.items()},
        }
        pack_id = pack_id_for(lang, "language")
        sources = collect_sources(source_registry, needed_sources)
        files = finalize_manifest(
            destination,
            pack_id=pack_id,
            pack_kind="language",
            lang=lang,
            tracks=curriculum_meta["tracks"],
            sources=sources,
            kinds=kinds,
            voices={},
            morphology=morphology,
            catalogs=catalogs,
            lesson_sequences=[],
        )
        destination.rename(output)
    print(f"Built {output} ({len(files)} payloads, {sum(item['bytes'] for item in files)} bytes)")


def build_corpus_pack(lang, output, source_registry, piper, reuse_voices_from, works_jobs):
    curriculum = load_language_curriculum(lang)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".typologue-corpus-{lang}-", dir=output.parent) as staging:
        temp = Path(staging)
        destination = temp / "pack"
        destination.mkdir()

        write_json(destination / "lessons.json", curriculum["lessons"])

        voice = None
        works = []
        if lang == "ja":
            voice = temp / "voice.htsvoice"
            extract_one(RAW_JA / "nitech-voice-1.05.tgz", voice, ".htsvoice")
            dictionary = os.environ.get("TYPOLOGUE_JTALK_DICT", "/var/lib/mecab/dic/open-jtalk/naist-jdic")
            works = cached_works(voice, dictionary, PACKS_ROOT / "builds/.works-cache", works_jobs)
            with (destination / "works.json").open("w", encoding="utf-8") as output_stream:
                json.dump(works, output_stream, ensure_ascii=False, separators=(",", ":"))
                output_stream.write("\n")

        voices = write_voices(destination, curriculum["lessons"], voice, piper, reuse_voices_from)

        notices = destination / "notices"
        notices.mkdir()
        shutil.copyfile(DEFS / "shared/notices/attribution.txt", notices / "attribution.txt")
        if lang == "ja":
            extract_one(RAW_JA / "nitech-voice-1.05.tgz", notices / "nitech-voice-license.txt", "/COPYING")
        elif lang == "en":
            shutil.copyfile(RAW_EN / "piper/ljspeech-MODEL_CARD", notices / "piper-model-card.txt")

        needed_sources = set(voices.values())
        for lesson in curriculum["lessons"]:
            needed_sources.add(lesson["source"])
            for sentence in lesson["sentences"]:
                for grammar in sentence.get("grammar", []):
                    needed_sources.add(grammar["source"])
                for unit in sentence.get("units", []):
                    if unit.get("gloss"):
                        needed_sources.add("editorial")
                    for evidence in unit.get("glossSenses", {}).values():
                        needed_sources.add(evidence["source"])
        for work in works:
            needed_sources.add(work["source"])

        kinds = {
            "lessons.json": "curriculum",
            **({"works.json": "works"} if works else {}),
        }
        pack_id = pack_id_for(lang, "corpus")
        sources = collect_sources(source_registry, needed_sources)
        files = finalize_manifest(
            destination,
            pack_id=pack_id,
            pack_kind="corpus",
            lang=lang,
            tracks=curriculum["tracks"],
            sources=sources,
            kinds=kinds,
            voices=voices,
            morphology={},
            catalogs={},
            lesson_sequences=curriculum["lessonSequences"],
        )
        destination.rename(output)
    print(f"Built {output} ({len(files)} payloads, {sum(item['bytes'] for item in files)} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=SUPPORTED_LANGUAGES,
                        help="Target language to build (ja, en, ko)")
    parser.add_argument("--kind", choices=SUPPORTED_KINDS,
                        help="Pack kind to build (language = dictionary/grammar/rules, corpus = lessons/works/audio)")
    parser.add_argument("--all", action="store_true",
                        help="Build all per-language language packs and corpus packs into language-packs/builds/<lang>/")
    parser.add_argument("--output", type=Path,
                        help="New output directory for a single --lang + --kind build")
    parser.add_argument("--piper", default=os.environ.get("TYPOLOGUE_PIPER", "piper"))
    parser.add_argument("--reuse-voices-from", type=Path,
                        help="Reuse verified WAVs for unchanged lessons from an existing unpacked pack")
    parser.add_argument("--works-jobs", type=int, default=min(4, os.cpu_count() or 1),
                        help="Concurrent Open JTalk analyzers for long works")
    args = parser.parse_args()
    if args.works_jobs < 1:
        parser.error("--works-jobs must be positive")

    if args.all:
        if args.output is not None:
            parser.error("--output cannot be combined with --all")
        targets = [(lang, kind, default_output_for(lang, kind))
                   for lang in SUPPORTED_LANGUAGES
                   for kind in SUPPORTED_KINDS]
    else:
        if not args.lang or not args.kind:
            parser.error("specify --all, or both --lang and --kind")
        targets = [(args.lang, args.kind, (args.output or default_output_for(args.lang, args.kind)).resolve())]

    for _, _, out in targets:
        if out.exists():
            parser.error(f"output already exists: {out}")

    source_registry = read_json(DEFS / "shared/curriculum/sources.json")
    for lang, kind, out in targets:
        if kind == "language":
            build_language_pack(lang, out, source_registry)
        else:
            build_corpus_pack(lang, out, source_registry, args.piper, args.reuse_voices_from, args.works_jobs)


if __name__ == "__main__":
    main()
