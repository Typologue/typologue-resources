"""Read the pinned Korean Basic Dictionary text export for SQLite compilation."""

import hashlib
import json
import unicodedata
import zipfile

ARCHIVE = "krdict-2026-11.zip"
URL = "https://krdict.korean.go.kr/dicBatchDownload?seq=223"
SHA256 = "347fe2d225ff2adb48e4ca04fc7ad2004ff4b051b16925b3f43f4d8ce9584adc"
EDITION = "KRDict 2026-11-19"
LANGUAGES = {
    "\uc911\uad6d\uc5b4": "zh-CN",
    "\uc601\uc5b4": "en",
    "\uc77c\ubcf8\uc5b4": "ja",
}
HEADWORD = "\ub2e8\uc5b4"
BEGINNER = "\ucd08\uae09"
VOCABULARY_GRADES = {
    BEGINNER: "beginner",
    "\uc911\uae09": "intermediate",
    "\uace0\uae09": "advanced",
    "\uc5c6\uc74c": "ungraded",
}
PRONUNCIATION = "\ubc1c\uc74c"
INFLECTION = "\ud65c\uc6a9"
SENSE_RELATIONS = {"\uc720\uc758\uc5b4": "nearSynonym", "\ubc18\ub300\ub9d0": "antonym"}
EXTRA_SENSE_RELATIONS = {
    "\ucc38\uace0\uc5b4": "crossReference",
    "\ub192\uc784\ub9d0": "honorificForm",
    "\ub0ae\ucda4\ub9d0": "lowerRegisterForm",
    "\uc900\ub9d0": "shortenedForm",
    "\ubcf8\ub9d0": "fullForm",
    "\uc791\uc740\ub9d0": "smallSoundVariant",
    "\ud070\ub9d0": "largeSoundVariant",
    "\uc5ec\ub9b0\ub9d0": "softSoundVariant",
    "\uc13c\ub9d0": "strongSoundVariant",
}
PARTS_OF_SPEECH = {
    "\uba85\uc0ac": "noun",
    "\uc758\uc874 \uba85\uc0ac": "noun",
    "\ub3d9\uc0ac": "verb",
    "\ud615\uc6a9\uc0ac": "adjective",
    "\ubd80\uc0ac": "adverb",
    "\ubcf4\uc870 \ub3d9\uc0ac": "auxiliary",
    "\ubcf4\uc870 \ud615\uc6a9\uc0ac": "auxiliary",
    "\ub300\uba85\uc0ac": "pronoun",
    "\uc870\uc0ac": "particle",
    "\uac10\ud0c4\uc0ac": "interjection",
    "\uc218\uc0ac": "numeral",
}


def records(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def features(record):
    return {item["att"]: item["val"] for item in records(record.get("feat"))
            if "att" in item and isinstance(item.get("val"), str)}


def clean(text):
    return unicodedata.normalize("NFC", text.strip())


def source_id(record):
    identity = record.get("val", "")
    if record.get("att") != "id" or not identity.isascii() or not identity.isdecimal():
        raise ValueError("Missing numeric identity in KRDict headword or sense")
    return identity


def glosses(sense):
    translations = {}
    for equivalent in records(sense.get("Equivalent")):
        fields = features(equivalent)
        reference = LANGUAGES.get(fields.get("language"))
        if reference is None:
            continue
        parts = [clean(fields.get(key, "")) for key in ("lemma", "definition")]
        gloss = "; ".join(dict.fromkeys(part for part in parts if part))
        if gloss:
            translations.setdefault(reference, []).append(gloss)
    return {reference: "; ".join(dict.fromkeys(values)) for reference, values in translations.items()}


def search_forms(entry, headword):
    forms = {headword: []}
    inflections = {}
    for index, form in enumerate(records(entry.get("WordForm")), 1):
        fields = features(form)
        kind = fields.get("type")
        if kind == PRONUNCIATION:
            surface = headword
        elif kind == INFLECTION:
            surface = clean(fields.get("writtenForm", ""))
            if not surface or not all("\uac00" <= syllable <= "\ud7a3" for syllable in surface):
                continue
        else:
            continue
        readings = forms.setdefault(surface, [])
        pronunciation = clean(fields.get("pronunciation", ""))
        if kind == INFLECTION and surface != headword:
            inflections.setdefault(surface, (index, pronunciation))
        if pronunciation and pronunciation not in readings:
            readings.append(pronunciation)
    forms = {surface: " / ".join(readings) for surface, readings in forms.items()}
    return forms, [{"kind": "inflection", "form": surface, "reading": pronunciation,
                    "field": "WordForm", "locator": f"WordForm[{index}]"}
                   for surface, (index, pronunciation) in inflections.items()]


def lexical_entries(path):
    if not path.is_file():
        raise ValueError(f"Missing {path}. Run resources/scripts/fetch.py to retrieve the pinned KRDict archive.")
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256:
            raise ValueError(f"SHA-256 mismatch for {path}")
        source.seek(0)
        with zipfile.ZipFile(source) as archive:
            # Read one publisher-provided JSON shard at a time. The provenanced ZIP is never extracted.
            for member in archive.infolist():
                with archive.open(member) as stream:
                    shard = json.load(stream)
                yield from shard["LexicalResource"]["Lexicon"]["LexicalEntry"]
                del shard


def rows(path, full, add_tags, relations):
    headwords = set()
    single_sense = {}
    pending = []
    for entry in lexical_entries(path):
        fields = features(entry)
        # The export reuses parent entry IDs for related proverbs and idioms.
        if fields.get("lexicalUnit") != HEADWORD or (not full and fields.get("vocabularyLevel") != BEGINNER):
            continue
        entry_id = source_id(entry)
        if entry_id in headwords:
            raise ValueError(f"Duplicate KRDict headword ID: {entry_id}")
        headwords.add(entry_id)
        headword = next(clean(form) for lemma in records(entry["Lemma"])
                        if (form := features(lemma).get("writtenForm")))
        forms, inflections = search_forms(entry, headword)
        source_pos = fields.get("partOfSpeech")
        pos = PARTS_OF_SPEECH.get(source_pos)
        tags = [{"axis": "partOfSpeech", "value": pos, "sourceTag": source_pos}] if pos else []
        source_grade = fields.get("vocabularyLevel")
        grade = VOCABULARY_GRADES.get(source_grade)
        publisher_tags = [{"axis": "publisherGrade", "value": grade, "sourceTag": source_grade}] if grade else []
        senses = records(entry.get("Sense"))
        for ordinal, sense in enumerate(senses):
            translations = glosses(sense)
            if not translations:
                continue
            identity = f"{entry_id}:{source_id(sense)}"
            add_tags("krdict", identity, tags, publisher_tags)
            if inflections:
                relations.forms("krdict", identity, inflections)
            if len(senses) == 1:
                single_sense[entry_id] = (headword, fields.get("homonym_number"), identity)
            for index, relation in enumerate(records(sense.get("SenseRelation")), 1):
                properties = features(relation)
                label = properties.get("type")
                kind = SENSE_RELATIONS.get(label) or EXTRA_SENSE_RELATIONS.get(label)
                if kind and properties.get("id") not in (None, "", "0"):
                    pending.append((identity, index, kind, properties))
            for reference, gloss in translations.items():
                for surface, reading in forms.items():
                    # Exact headwords precede inflected forms. Keep the publisher's sense order.
                    rank = ordinal if surface == headword else ordinal + 100
                    yield ("ko", reference, surface.lower(), headword, reading, gloss, "krdict", identity, rank)
    seen = set()
    for identity, ordinal, kind, properties in pending:
        target = single_sense.get(properties["id"])
        if target is None:
            continue
        headword, homonym, target_identity = target
        key = (identity, kind, target_identity)
        if (target_identity != identity and headword == properties.get("lemma")
                and homonym == properties.get("homonymNumber") and key not in seen):
            if kind in SENSE_RELATIONS.values():
                relations.krdict_edge(identity, ordinal, kind, target_identity)
            else:
                relations.sense_edge("krdict", identity, kind, ordinal, target_identity, headword)
            seen.add(key)
