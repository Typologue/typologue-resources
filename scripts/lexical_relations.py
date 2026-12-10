"""Compile sense-scoped dictionary forms and explicitly sourced relations."""

from collections import defaultdict
import json

SCHEMA = """
CREATE TABLE lexical_form_sets (id INTEGER PRIMARY KEY, forms TEXT NOT NULL);
CREATE TABLE lexical_forms (
  source TEXT NOT NULL, entry TEXT NOT NULL,
  form_set INTEGER NOT NULL REFERENCES lexical_form_sets(id),
  PRIMARY KEY (source, entry)
) WITHOUT ROWID;
CREATE TABLE krdict_relations (
  entry TEXT NOT NULL, ordinal INTEGER NOT NULL, kind TEXT NOT NULL, target_entry TEXT NOT NULL,
  PRIMARY KEY (entry, ordinal)
) WITHOUT ROWID;
CREATE INDEX krdict_sense_lookup ON senses(entry, reference, rank, search) WHERE source = 'krdict';
CREATE TABLE lexical_sense_relations (
  source TEXT NOT NULL, entry TEXT NOT NULL, kind TEXT NOT NULL, ordinal INTEGER NOT NULL,
  target_entry TEXT NOT NULL, surface TEXT NOT NULL, search TEXT NOT NULL, reading TEXT,
  PRIMARY KEY (source, entry, kind, ordinal)
) WITHOUT ROWID;
"""
JMDICT_INDEX = """
CREATE INDEX jmdict_sense_lookup ON senses(entry, reference, search, rank) WHERE source = 'jmdict'
"""


class Relations:
    def __init__(self):
        self.form_sets = {}
        self.sense_forms = []
        self.krdict_edges = []
        self.sense_edges = []
        self.jmdict_pending = []

    def forms(self, source, entry, forms):
        payload = json.dumps(forms, ensure_ascii=False, separators=(",", ":"))
        form_set = self.form_sets.setdefault(payload, len(self.form_sets) + 1)
        self.sense_forms.append((source, entry, form_set))

    def krdict_edge(self, source, ordinal, kind, target):
        self.krdict_edges.append((source, ordinal, kind, target))

    def sense_edge(self, source, entry, kind, ordinal, target, surface, reading=None):
        self.sense_edges.append((source, entry, kind, ordinal, target, surface, surface.lower(), reading))

    def jmdict_references(self, entry, sense):
        for field, kind in (("related", "crossReference"), ("antonym", "antonym")):
            entries = sense.get(field)
            if not isinstance(entries, list):
                continue
            for ordinal, components in enumerate(entries, 1):
                reference = jmdict_reference(components)
                if reference is not None:
                    self.jmdict_pending.append((entry, kind, ordinal, reference))

    def resolve_jmdict(self, db, words):
        db.execute(JMDICT_INDEX)
        targets = jmdict_targets(words, {reference for _, _, _, reference in self.jmdict_pending})
        installed = {}
        seen = set()
        for entry, kind, ordinal, reference in self.jmdict_pending:
            target = targets.get(reference)
            if target is None or target == entry:
                continue
            surface, reading, _ = reference
            key = (entry, kind, target, surface, reading)
            if key in seen:
                continue
            pair = (target, surface)
            if pair not in installed:
                installed[pair] = db.execute(
                    "SELECT 1 FROM senses WHERE source = 'jmdict' AND entry = ? "
                    "AND reference = 'en' AND search = ? AND headword = ? LIMIT 1",
                    (target, surface.lower(), surface),
                ).fetchone() is not None
            if installed[pair]:
                self.sense_edge("jmdict", entry, kind, ordinal, target, surface, reading)
                seen.add(key)
        self.jmdict_pending.clear()

    def write(self, db):
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO lexical_form_sets (forms, id) VALUES (?, ?)", self.form_sets.items())
        db.executemany("INSERT INTO lexical_forms VALUES (?, ?, ?)", self.sense_forms)
        db.executemany("INSERT INTO krdict_relations VALUES (?, ?, ?, ?)", self.krdict_edges)
        db.executemany("INSERT INTO lexical_sense_relations VALUES (?, ?, ?, ?, ?, ?, ?, ?)", self.sense_edges)


def jmdict_reference(components):
    if not isinstance(components, list) or not 1 <= len(components) <= 3:
        return None
    sense = components[-1] if type(components[-1]) is int else None
    forms = components[:-1] if sense is not None else components
    if not 1 <= len(forms) <= 2 or (sense is not None and sense < 1):
        return None
    if any(not isinstance(form, str) or not form or form != form.strip()
           or not form.isprintable() or len(form.encode("utf-8")) > 512 for form in forms):
        return None
    return forms[0], forms[1] if len(forms) == 2 else None, sense


def jmdict_targets(words, references):
    by_spelling = defaultdict(list)
    for reference in references:
        by_spelling[reference[0]].append(reference)
    targets = {}
    for word in words:
        word_refs = {reference for form in word["kanji"] + word["kana"]
                     for reference in by_spelling.get(form["text"], ())}
        for spelling, reading, ordinal in word_refs:
            reference = (spelling, reading, ordinal)
            if reference in targets and targets[reference] is None:
                continue
            for index, sense in enumerate(word["sense"], 1):
                if ordinal is not None and index != ordinal:
                    continue
                if any(form["form"] == spelling for form in jmdict_forms(word, sense, reading)):
                    identity = f"{word['id']}:{index}"
                    if reference in targets and targets[reference] != identity:
                        targets[reference] = None
                        break
                    targets[reference] = identity
    return targets


def jmdict_form_readings(word, sense, restricted_reading=None):
    def admits(restrictions, spelling):
        return "*" in restrictions or spelling in restrictions

    kanji_scope = sense["appliesToKanji"]
    spellings = [(i, form["text"]) for i, form in enumerate(word["kanji"], 1)
                 if admits(kanji_scope, form["text"])]
    readings = [(i, form) for i, form in enumerate(word["kana"], 1)
                if admits(sense["appliesToKana"], form["text"])
                and (restricted_reading is None or restricted_reading == form["text"])]
    for index, spelling in spellings:
        applicable = [form for _, form in readings if admits(form["appliesToKanji"], spelling)]
        applicable.sort(key=lambda form: spelling not in form["appliesToKanji"])
        if applicable:
            yield spelling, tuple(dict.fromkeys(form["text"] for form in applicable)), "kanji", index
    for index, form in readings:
        spelling = form["text"]
        if "*" in kanji_scope or any(admits(form["appliesToKanji"], written) for _, written in spellings):
            yield spelling, (spelling,), "kana", index


def jmdict_forms(word, sense, restricted_reading=None):
    forms = {}
    for spelling, readings, field, index in jmdict_form_readings(word, sense, restricted_reading):
        if spelling in forms:
            continue
        form = {"kind": "alternateForm", "form": spelling, "field": field, "locator": f"{field}[{index}]"}
        if field == "kanji":
            form["reading"] = readings[0]
        forms[spelling] = form
    return list(forms.values())
