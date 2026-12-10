"""Compile Princeton WordNet senses and their published lexical relationships."""

from collections import defaultdict
from dataclasses import dataclass
import hashlib
import re
import tarfile

ARCHIVE = "wn3.1.dict.tar.gz"
URL = f"https://wordnetcode.princeton.edu/{ARCHIVE}"
SHA256 = "3f7d8be8ef6ecc7167d39b10d66954ec734280b5bdcd57f7d9eafe429d11c22a"
EDITION = "Princeton WordNet 3.1"
DATA_PARTS = {"noun": "n", "verb": "v", "adj": "a", "adv": "r"}
SENSE_TYPES = {"1": "n", "2": "v", "3": "a", "4": "r", "5": "s"}
PART_NAMES = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}
POINTERS = {"!": "antonym", "+": "derivation"}
ADJECTIVE_MARKER = re.compile(r"\((?:a|p|ip)\)$")
SCHEMA = """
CREATE UNIQUE INDEX wordnet_sense_lookup ON senses(entry) WHERE source = 'wordnet';
CREATE TABLE wordnet_synset_members (
  synset TEXT NOT NULL, ordinal INTEGER NOT NULL, entry TEXT NOT NULL, surface TEXT NOT NULL,
  PRIMARY KEY (synset, ordinal)
) WITHOUT ROWID;
CREATE UNIQUE INDEX wordnet_member_entry ON wordnet_synset_members(entry);
CREATE TABLE wordnet_pointers (
  entry TEXT NOT NULL REFERENCES wordnet_synset_members(entry),
  kind TEXT NOT NULL, ordinal INTEGER NOT NULL,
  target_entry TEXT NOT NULL REFERENCES wordnet_synset_members(entry), locator TEXT NOT NULL,
  PRIMARY KEY (entry, kind, ordinal)
) WITHOUT ROWID;
CREATE VIEW wordnet_links AS
SELECT source.entry, 'synonym' AS kind, target.ordinal, target.entry AS target_entry,
       target.surface, source.synset || ' word ' || target.ordinal AS locator
FROM wordnet_synset_members AS source
JOIN wordnet_synset_members AS target USING (synset)
WHERE target.entry != source.entry
UNION ALL
SELECT pointer.entry, pointer.kind, pointer.ordinal, pointer.target_entry, target.surface, pointer.locator
FROM wordnet_pointers AS pointer JOIN wordnet_synset_members AS target ON target.entry = pointer.target_entry;
CREATE TABLE wordnet_aliases (
  surface TEXT NOT NULL, lemma TEXT NOT NULL, part TEXT NOT NULL,
  PRIMARY KEY (surface, lemma, part)
) WITHOUT ROWID;
"""


@dataclass(frozen=True, slots=True)
class Sense:
    entry: str
    headword: str
    speech: str
    rank: int
    gloss: str


@dataclass(frozen=True, slots=True)
class Synset:
    locator: str
    members: tuple[Sense | None, ...]
    pointers: tuple[tuple[int, str, str, str, int, int], ...]


def _lines(archive, name):
    with archive.extractfile(f"dict/{name}") as source:
        for row in source:
            yield row.decode("ascii").rstrip()


def write_notice(archive_path, destination):
    with tarfile.open(archive_path, "r:gz") as archive:
        header = []
        for row in _lines(archive, "data.noun"):
            if not row.startswith("  "):
                break
            number, _, content = row.lstrip().partition(" ")
            if number != str(len(header) + 1):
                raise ValueError("invalid WordNet license header line number")
            header.append(content)
    if len(header) != 29 or not header[13].startswith("WordNet 3.1 Copyright 2011 by Princeton University."):
        raise ValueError("missing WordNet 3.1 license header")
    destination.write_text("\n".join(header) + "\n", encoding="ascii")


def _sense_index(archive):
    index = {}
    for row in _lines(archive, "index.sense"):
        entry, offset, rank, _ = row.split()
        lemma, identity = entry.rsplit("%", 1)
        speech, lex_file, lex_id, _, _ = identity.split(":")
        index[SENSE_TYPES[speech], offset, lemma, lex_file, int(lex_id)] = (entry, int(rank))
    return index


def _load(archive):
    index = _sense_index(archive)
    synsets = {}
    senses = {}
    for filename, part in DATA_PARTS.items():
        data_file = f"data.{filename}"
        for row in _lines(archive, data_file):
            if row.startswith("  "):
                continue
            record, bar, gloss = row.partition("|")
            fields = record.split()
            offset, lex_file, speech, size = fields[:4]
            gloss = gloss.strip()
            if not bar or not gloss:
                raise ValueError(f"missing WordNet gloss in {data_file} at {offset}")
            end = 4 + int(size, 16) * 2
            members = []
            for word, lex_id in zip(fields[4:end:2], fields[5:end:2], strict=True):
                if part == "a":
                    word = ADJECTIVE_MARKER.sub("", word)
                identity = index.get((speech, offset, word.lower(), lex_file, int(lex_id, 16)))
                # A few lexical slots in the release have no published sense key.
                if identity is None:
                    members.append(None)
                    continue
                entry, rank = identity
                if entry not in senses:
                    senses[entry] = Sense(entry, word.replace("_", " "), speech, rank, gloss)
                members.append(senses[entry])
            count = int(fields[end])
            pointers = []
            for ordinal in range(1, count + 1):
                pointer_start = end + 1 + (ordinal - 1) * 4
                symbol, target, target_part, slots = fields[pointer_start:pointer_start + 4]
                kind = POINTERS.get(symbol)
                if kind is not None:
                    source_slot, target_slot = int(slots[:2], 16), int(slots[2:], 16)
                    if not 0 < source_slot <= len(members) or target_slot <= 0:
                        raise ValueError(f"invalid WordNet lexical pointer in {data_file} at {offset}")
                    pointers.append((ordinal, kind, target_part, target, source_slot, target_slot))
            synsets[part, offset] = Synset(f"{data_file} {offset}", tuple(members), tuple(pointers))
    if len(senses) != len(index):
        raise ValueError("WordNet data files do not resolve all published sense keys")
    return synsets, senses


def _aliases(archive, senses, wanted):
    parts_by_lemma = defaultdict(set)
    for sense in senses.values():
        parts_by_lemma[sense.headword.lower()].add(PART_NAMES[sense.speech])
    aliases = set()
    for filename, speech in DATA_PARTS.items():
        part = PART_NAMES[speech]
        for row in _lines(archive, f"{filename}.exc"):
            surface, *lemmas = row.lower().split()
            surface = surface.replace("_", " ")
            if wanted is not None and surface not in wanted:
                continue
            for lemma in lemmas:
                lemma = lemma.replace("_", " ")
                if surface != lemma and part in parts_by_lemma.get(lemma, ()):
                    aliases.add((surface, lemma, part))
    return sorted(aliases)


def _members(synset):
    seen = set()
    for ordinal, member in enumerate(synset.members, 1):
        if member is not None and member.entry not in seen:
            seen.add(member.entry)
            yield ordinal, member


def _pointers(synset, synsets, sources):
    for ordinal, kind, target_part, offset, source_slot, target_slot in synset.pointers:
        source = synset.members[source_slot - 1]
        if source is None or source.entry not in sources:
            continue
        target_synset = synsets.get((target_part, offset))
        if target_synset is None or target_slot > len(target_synset.members):
            raise ValueError(f"unresolved WordNet pointer in {synset.locator} at pointer {ordinal}")
        target = target_synset.members[target_slot - 1]
        if target is not None and target.entry != source.entry:
            yield (source.entry, kind, ordinal, target.entry, f"{synset.locator} pointer {ordinal}")


def write(db, archive_path, wanted, add_tags):
    with archive_path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256:
            raise ValueError(f"SHA-256 mismatch for {archive_path.name}")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r:gz") as archive:
            synsets, senses = _load(archive)
            aliases = _aliases(archive, senses, wanted)

    if wanted is None:
        installed = senses.keys()
    else:
        alias_lemmas = {(lemma, part) for _, lemma, part in aliases}
        seeds = {entry for entry, sense in senses.items()
                 if sense.headword.lower() in wanted
                 or (sense.headword.lower(), PART_NAMES[sense.speech]) in alias_lemmas}
        installed = seeds | {pointer[3] for synset in synsets.values()
                             for pointer in _pointers(synset, synsets, seeds)}
        for synset in synsets.values():
            if any(member is not None and member.entry in seeds for member in synset.members):
                installed.update(member.entry for _, member in _members(synset))

    def rows():
        for entry in sorted(installed):
            sense = senses[entry]
            part = {"axis": "partOfSpeech", "value": PART_NAMES[sense.speech], "sourceTag": sense.speech}
            add_tags("wordnet", entry, [part])
            yield ("en", "en", sense.headword.lower(), sense.headword, "", sense.gloss, "wordnet", entry, sense.rank)

    db.executescript(SCHEMA)
    db.executemany("INSERT INTO senses VALUES (?,?,?,?,?,?,?,?,?)", rows())
    db.executemany("INSERT INTO wordnet_aliases VALUES (?,?,?)", aliases)
    db.executemany("INSERT INTO wordnet_synset_members VALUES (?,?,?,?)", (
        (synset.locator, ordinal, member.entry, member.headword)
        for synset in synsets.values() for ordinal, member in _members(synset)
        if member.entry in installed
    ))
    db.executemany("INSERT INTO wordnet_pointers VALUES (?,?,?,?,?)", (
        pointer for synset in synsets.values() for pointer in _pointers(synset, synsets, installed)
        if pointer[3] in installed
    ))
