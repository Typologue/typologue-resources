"""Compile complete Aozora Bunko fixtures into draft Japanese work records."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata


WORKS = (
    ("soseki-i-am-a-cat", "aozora", "\u590f\u76ee\u6f31\u77f3"),
    ("miyazawa-the-cat-office", "aozora-miyazawa", "\u5bae\u6ca2\u8ce2\u6cbb"),
)
FIXTURES = Path(__file__).resolve().parents[1] / "language-packs/definitions/ja/corpus"
REVIEWED_READINGS = Path(__file__).resolve().parents[1] / "language-packs/definitions/ja/curriculum/aozora-work-readings.json"
DELIMITER = "-" * 55
NOTE = re.compile(r"(\u203b)?\uff3b\uff03([^\uff3d]*)\uff3d")
CHAPTER = re.compile(r"\uff3b\uff03[^\uff3d]*\uff3d([^\uff3b]+)\uff3b\uff03[^\uff3d]*\u4e2d\u898b\u51fa\u3057\uff3d")
RUBY = re.compile(r"(?:\uff5c([^\u300a\uff5c]+)|([\u3400-\u9fff\U00020000-\U0002fa1f\u3005\u3006\u3007\u30f5\u30f6]+))\u300a([^\u300b]+)\u300b")
SENTENCE_END = frozenset("\u3002\uff01\uff1f!?")
SENTENCE_CLOSE = frozenset("\u300d\u300f\u3011\uff09\u3015\uff3d\u201d\u2019)]")
KANA = re.compile(r"[\u3041-\u3096\u30a1-\u30fa\u30fc\u30fd\u30fe\u309d\u309e]")
HAN = re.compile(r"[\u3400-\u9fff\U00020000-\U0002fa1f\u3005\u3006\u3007]")
ASCII_WORD = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
SMALL_KANA = {
    "\u3083": "ya", "\u3085": "yu", "\u3087": "yo", "\u3041": "a", "\u3043": "i",
    "\u3045": "u", "\u3047": "e", "\u3049": "o", "\u308e": "wa",
}
ROMAJI = dict(zip(
    "\u3041\u3042\u3043\u3044\u3045\u3046\u3047\u3048\u3049\u304a"
    "\u304b\u304c\u304d\u304e\u304f\u3050\u3051\u3052\u3053\u3054"
    "\u3055\u3056\u3057\u3058\u3059\u305a\u305b\u305c\u305d\u305e"
    "\u305f\u3060\u3061\u3062\u3063\u3064\u3065\u3066\u3067\u3068\u3069"
    "\u306a\u306b\u306c\u306d\u306e\u306f\u3070\u3071\u3072\u3073\u3074"
    "\u3075\u3076\u3077\u3078\u3079\u307a\u307b\u307c\u307d\u307e\u307f\u3080\u3081\u3082"
    "\u3083\u3084\u3085\u3086\u3087\u3088\u3089\u308a\u308b\u308c\u308d"
    "\u308e\u308f\u3090\u3091\u3092\u3093\u3094\u3095\u3096\u30fc",
    ("xa a xi i xu u xe e xo o "
     "ka ga ki gi ku gu ke ge ko go sa za shi ji su zu se ze so zo "
     "ta da chi di xtsu tsu du te de to do na ni nu ne no ha ba pa hi bi pi "
     "fu bu pu he be pe ho bo po ma mi mu me mo xya ya xyu yu xyo yo ra ri ru re ro "
     "xwa wa wi we wo n vu xka xke -").split(),
    strict=True,
))
YOON_STEMS = dict(zip("ki gi shi ji chi di ni hi bi pi mi ri".split(),
                      "ky gy sh j ch dy ny hy by py my ry".split(), strict=True))


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    reading: str
    particle: bool = False


@dataclass
class Sentence:
    text: str
    ruby: list[Token]
    paragraph_end: bool


def source_path(work_id):
    return FIXTURES / f"{work_id}.txt"


def gaiji(match):
    if not match[1]:
        return ""
    code = re.search(r"([12])-(\d{1,2})-(\d{1,2})\s*$", match[2])
    if not code:
        raise ValueError(f"unresolved gaiji in source: {match[0]!r}")
    plane, row, cell = (int(code[i]) for i in (1, 2, 3))
    cell_bytes = bytes((row + 0xA0, cell + 0xA0))
    return (b"\x8f" + cell_bytes if plane == 2 else cell_bytes).decode("euc_jis_2004")


def paragraph(raw):
    text = NOTE.sub(gaiji, raw)
    text = re.sub(r"\u3014([^\u3015]*)\u3015",
                  lambda m: m[1].replace("ae&", "\u00e6").replace("AE&", "\u00c6"), text)
    ruby = []
    pieces = []
    offset = 0
    previous = 0
    for mark in RUBY.finditer(text):
        preceding = text[previous:mark.start()]
        word = mark[1] or mark[2]
        offset += len(preceding)
        ruby.append(Token(offset, offset + len(word), mark[3]))
        pieces.extend((preceding, word))
        offset += len(word)
        previous = mark.end()
    pieces.append(text[previous:])
    base = "".join(pieces)
    if any(character in base for character in "\u300a\u300b\uff5c"):
        raise ValueError(f"unparsed source ruby: {base[:180]!r}")
    return base, ruby


def sentence_ranges(text, ruby):
    start = 0
    index = 0
    while index < len(text):
        if text[index] in SENTENCE_END:
            stop = index + 1
            while stop < len(text) and (text[stop] in SENTENCE_END or text[stop] in SENTENCE_CLOSE):
                stop += 1
            closed_quote = text[stop - 1] in SENTENCE_CLOSE
            attributed = closed_quote and text.startswith(("\u3068", "\u3063\u3066"), stop)
            if not attributed and all(not mark.start < stop < mark.end for mark in ruby):
                yield start, stop
                start = stop
            index = stop
        else:
            index += 1
    if start < len(text):
        yield start, len(text)


def parse_source(path):
    raw = path.read_text(encoding="utf-8")
    front, _, body_archive = raw.split(DELIMITER, 2)
    body, imprint = body_archive.split("\n\u5e95\u672c\uff1a", 1)
    if not imprint.strip() or not body.strip():
        raise ValueError(f"unexpected Aozora fixture layout in {path}")
    title = front.splitlines()[0]
    chapters = []
    sentences = []
    published_paragraphs = []
    for line in body.splitlines():
        line = line.strip()
        match = CHAPTER.fullmatch(line)
        if match:
            chapters.append({"title": match[1].strip(), "start": len(sentences)})
            continue
        text, ruby = paragraph(line)
        if not text.strip():
            continue
        # Preserve punctuation-only layout lines when there is a preceding span.
        if not KANA.search(text) and not HAN.search(text) and not ASCII_WORD.search(text) and sentences:
            sentences[-1].text += text
            published_paragraphs[-1] += text
            continue
        published_paragraphs.append(text)
        for start, end in sentence_ranges(text, ruby):
            marks = [Token(span.start - start, span.end - start, span.reading)
                     for span in ruby if start <= span.start and span.end <= end]
            fragment = text[start:end]
            if not KANA.search(fragment) and not HAN.search(fragment) and not ASCII_WORD.search(fragment):
                if sentences and start:
                    sentences[-1].text += fragment
                    sentences[-1].paragraph_end = end == len(text)
                    continue
            sentences.append(Sentence(fragment, marks, end == len(text)))
    if not chapters:
        chapters = [{"title": None, "start": 0}]
    reconstructed = []
    paragraph_text = []
    for sentence in sentences:
        paragraph_text.append(sentence.text)
        if sentence.paragraph_end:
            reconstructed.append("".join(paragraph_text))
            paragraph_text = []
    if paragraph_text or reconstructed != published_paragraphs:
        raise ValueError(f"sentences do not reconstruct the canonical body of {path.name}")
    if chapters[0]["start"] != 0:
        raise ValueError(f"expected the first chapter at the start of {path.name}")
    return title, chapters, sentences


def kana_spelling(text):
    normalized = unicodedata.normalize("NFKC", text)
    return "".join(chr(ord(ch) - 0x60) if "\u30a1" <= ch <= "\u30f6" else ch
                   for ch in normalized)


def romanize(reading):
    kana = kana_spelling(reading)
    mora = []
    index = 0
    while index < len(kana):
        ch = kana[index]
        part = ROMAJI.get(ch)
        if part is None:
            if ch in "\u309d\u309e\u30fd\u30fe" and index:
                repeated = unicodedata.normalize("NFC", kana[index - 1] + ("\u3099" if ch in "\u309e\u30fe" else ""))
                part = ROMAJI.get(repeated)
            if part is None:
                return None
        following = kana[index + 1:index + 2]
        if following in SMALL_KANA and part not in ("n", "xtsu", "-") and not part.startswith("x"):
            glide = SMALL_KANA[following]
            if part in YOON_STEMS and glide.startswith("y"):
                stem = YOON_STEMS[part]
                part = stem + glide[1:]
            elif glide[0] != "y" and part[-1] in "aiueo" and len(part) > 1:
                part = part[:-1] + glide
            else:
                part += ROMAJI[following]
            index += 1
        mora.append(part)
        index += 1
    for index, part in enumerate(mora[:-1]):
        if part == "xtsu" and mora[index + 1][0] not in "aiueonx-":
            following = mora[index + 1]
            mora[index] = "t" if following.startswith("ch") else following[0]
    shown = "".join(mora)
    keys = "".join("nn" if part == "n" else part for part in mora)
    return (shown, keys) if keys else None


def normalized_text(text):
    chars = []
    owners = []
    for index, char in enumerate(text):
        normalized = unicodedata.normalize("NFKC", char)
        for item in normalized:
            if not item.isspace():
                chars.append(item)
                owners.append(index)
    return "".join(chars), owners


def match_analysis(text, rows):
    source, source_offsets = normalized_text(text)
    surfaces = [normalized_text(row[0])[0] for row in rows]
    analysis = "".join(surfaces)
    aligned = {}
    if source != analysis:
        matcher = difflib.SequenceMatcher(None, analysis, source, autojunk=False)
        for actual, original, size in matcher.get_matching_blocks():
            aligned.update((actual + i, original + i) for i in range(size))
    tokens = []
    offset = 0
    for surface, row in zip(surfaces, rows):
        begin = offset
        offset += len(surface)
        if not surface or row[1] == "\u8a18\u53f7":
            continue
        if source == analysis:
            start = begin
        else:
            start = aligned.get(begin)
            if start is None or any(aligned.get(begin + i) != start + i for i in range(len(surface))):
                continue
        left = source_offsets[start]
        right = source_offsets[start + len(surface) - 1] + 1
        # A compatibility decomposition can expose part of a single source glyph.
        if ((start and source_offsets[start - 1] == left)
                or (start + len(surface) < len(source_offsets)
                    and source_offsets[start + len(surface)] == right - 1)):
            continue
        tokens.append(Token(left, right, row[8], row[1] == "\u52a9\u8a5e"))
    return tokens


def analyze_chunk(chunk, dictionary, voice):
    text = "".join(text for _, _, text in chunk)
    if not text.strip():
        return []
    result = subprocess.run(
        ["open_jtalk", "-x", dictionary, "-m", str(voice), "-r", "8", "-ot", "/dev/stdout"],
        input=(text + "\n").encode(), capture_output=True, check=True,
    )
    data = result.stdout.split(b"\n\n", 1)[0]
    # The HTS label stream follows this header and can contain locale-dependent bytes.
    rows = [fields for line in data.decode("utf-8", errors="replace").splitlines()[1:]
            if len(fields := line.split(",")) == 13]
    matched = []
    offset = 0
    tokens = iter(match_analysis(text, rows))
    token = next(tokens, None)
    for sentence, part_start, part in chunk:
        limit = offset + len(part)
        while token is not None and token.start < limit:
            if token.start >= offset and token.end <= limit:
                matched.append((sentence, Token(token.start - offset + part_start,
                                                token.end - offset + part_start,
                                                token.reading, token.particle)))
            token = next(tokens, None)
        offset = limit
    return matched


def chunks(sentences):
    batch = []
    size = 0
    # Keep enough headroom for Open JTalk's expansions of numbers and Latin text.
    byte_limit = 450
    for index, sentence in enumerate(sentences):
        offset = 0
        while offset < len(sentence.text):
            end = offset
            available = byte_limit - size
            used = 0
            while end < len(sentence.text):
                count = len(sentence.text[end].encode())
                if used + count > available:
                    break
                used += count
                end += 1
            if end < len(sentence.text) and batch:
                yield batch
                batch = []
                size = 0
                continue
            if end < len(sentence.text):
                separator = sentence.text.rfind("\u3001", offset, end)
                if separator >= offset + (end - offset) // 2:
                    end = separator + 1
                    used = len(sentence.text[offset:end].encode())
            batch.append((index, offset, sentence.text[offset:end]))
            size += used
            offset = end
            if end < len(sentence.text) or size >= byte_limit - 4:
                yield batch
                batch = []
                size = 0
    if batch:
        yield batch


def typing_unit(surface, reading, particle=False, show=True):
    split = romanize(reading)
    if split is None:
        return None
    annotation, keys = split
    unit = {"text": surface, "keys": [keys]}
    if show:
        unit.update(reading=reading, romaji=annotation)
    if particle and surface == "\u306f":
        unit.update(romaji="ha", pronunciation="wa", keys=["ha"])
    return unit


def fallback_units(text):
    offset = 0
    while offset < len(text):
        char = text[offset]
        if KANA.fullmatch(char):
            end = offset + 1
            while end < len(text) and KANA.fullmatch(text[end]):
                end += 1
            surface = text[offset:end]
            unit = typing_unit(surface, surface, show=False)
            if unit:
                yield unit
                offset = end
                continue
        ascii_text = unicodedata.normalize("NFKC", char)
        if ascii_text.isascii() and ascii_text.isalnum():
            end = offset + 1
            while end < len(text):
                next_char = unicodedata.normalize("NFKC", text[end])
                if not (next_char.isascii() and next_char.isalnum()):
                    break
                end += 1
            yield {"text": text[offset:end], "keys": [unicodedata.normalize("NFKC", text[offset:end]).lower()]}
            offset = end
            continue
        yield {"text": char, "keys": []}
        offset += 1


def crossing_reading(sentence, token, marks):
    """Recover one Han run from a tokenizer reading bounded by source kana."""
    if any(mark.start < token.start or mark.end > token.end for mark in marks):
        return None
    parts = []
    start = token.start
    for mark in marks:
        parts.append((start, mark.start, None))
        parts.append((mark.start, mark.end, mark.reading))
        start = mark.end
    parts.append((start, token.end, None))

    readings = []
    missing = None
    for left, right, authored in parts:
        surface = sentence.text[left:right]
        written = list(HAN.finditer(surface)) if authored is None else []
        if not written:
            readings.append(kana_spelling(surface if authored is None else authored))
            continue
        # An all-Han fragment can be a tokenizer segmentation mistake. Require
        # literal kana in the same fragment, with only one contiguous Han run.
        before = kana_spelling(surface[:written[0].start()])
        after = kana_spelling(surface[written[-1].end():])
        if (missing is not None or not before + after
                or written[-1].end() - written[0].start() != len(written)
                or not all(KANA.fullmatch(char) for char in before + after)):
            return None
        missing = (left, right, len(readings), before, after)
        readings.append("")

    if missing is None:
        return None
    left, right, index, before, after = missing
    prefix = "".join(readings[:index]) + before
    suffix = after + "".join(readings[index + 1:])
    reading = kana_spelling(token.reading)
    if (len(prefix) + len(suffix) >= len(reading)
            or not reading.startswith(prefix) or not reading.endswith(suffix)
            or romanize(reading) is None):
        return None
    han_start = len(prefix)
    han_end = len(reading) - len(suffix)
    start = han_start - len(before)
    end = han_end + len(after)
    if any(reading[boundary:boundary + 1] in SMALL_KANA
           for boundary in (start, han_start, han_end, end)):
        return None
    return Token(left, right, reading[start:end])


def compile_sentence(sentence, candidates, stats):
    ruby = sentence.ruby
    stats["source_ruby"] += len(ruby)
    from_tokenizer = [token for token in candidates if all(
        token.end <= mark.start or mark.end <= token.start for mark in ruby
    )]
    spans = sorted(ruby + from_tokenizer, key=lambda token: token.start)
    units = []
    offset = 0
    for span in spans:
        if span.start < offset:
            raise ValueError("overlapping source reading spans")
        units.extend(fallback_units(sentence.text[offset:span.start]))
        surface = sentence.text[span.start:span.end]
        source_ruby = span in ruby
        normalized = unicodedata.normalize("NFKC", surface)
        reading = span.reading if source_ruby else kana_spelling(span.reading)
        unit = None
        if not (normalized.isascii() and normalized.isalnum() and not source_ruby):
            unit = typing_unit(surface, reading, span.particle, source_ruby or bool(HAN.search(surface)) or span.particle)
        if unit:
            units.append(unit)
        else:
            pending = list(fallback_units(surface))
            if source_ruby:
                # Preserve atypical ruby as reading metadata even when it has no direct romaji.
                unit = {"text": surface, "reading": span.reading, "keys": []}
                reading_keys = "".join(part["keys"][0] for part in pending if part["keys"])
                if reading_keys:
                    unit["keys"].append(reading_keys)
                units.append(unit)
            else:
                units.extend(pending)
        offset = span.end
    units.extend(fallback_units(sentence.text[offset:]))
    if "".join(unit["text"] for unit in units) != sentence.text:
        raise ValueError("typing units do not reconstruct a source sentence")
    stats["units"] += len(units)
    stats["untyped_han"] += sum(len(HAN.findall(unit["text"])) for unit in units if not unit["keys"])
    stats["han"] += len(HAN.findall(sentence.text))
    return {"text": sentence.text, "speaker": None, "units": units, "translations": {}, "grammar": [],
            "paragraphEnd": sentence.paragraph_end}


def apply_reviewed_readings(rows, source_sentences, readings):
    by_sentence = defaultdict(list)
    for entry in readings:
        index = entry["sentence"]
        if not 0 <= index < len(rows):
            raise ValueError(f"reviewed reading is outside the work: {entry!r}")
        by_sentence[index].append(entry)

    revised = list(rows)
    for index, entries in by_sentence.items():
        row = rows[index]
        original = row["units"]
        boundaries = {0: 0}
        offset = 0
        for unit_index, unit in enumerate(original, 1):
            offset += len(unit["text"])
            boundaries[offset] = unit_index

        units = []
        previous = 0
        for entry in sorted(entries, key=lambda item: item["start"]):
            start, surface = entry["start"], entry["text"]
            end = start + len(surface)
            if (not surface or row["text"][start:end] != surface
                    or start not in boundaries or end not in boundaries
                    or boundaries[start] < previous):
                raise ValueError(f"reviewed reading must match whole source units: {entry!r}")
            if any(start < mark.end and mark.start < end for mark in source_sentences[index].ruby):
                raise ValueError(f"reviewed reading overlaps source ruby: {entry!r}")
            left, right = boundaries[start], boundaries[end]
            if not any(not unit["keys"] and HAN.search(unit["text"]) for unit in original[left:right]):
                raise ValueError(f"reviewed reading must cover an untyped Han character: {entry!r}")
            replacement = typing_unit(surface, entry["reading"])
            if replacement is None:
                raise ValueError(f"reviewed reading has no romaji keys: {entry!r}")
            units.extend(original[previous:left])
            units.append(replacement)
            previous = right
        units.extend(original[previous:])
        revised[index] = {**row, "units": units}
    return revised


def compile_works(voice, dictionary, jobs):
    works = []
    reviewed = json.loads(REVIEWED_READINGS.read_text(encoding="utf-8"))
    if reviewed.keys() != {work_id for work_id, _, _ in WORKS}:
        raise ValueError("reviewed readings must identify the bundled Aozora works")
    with ThreadPoolExecutor(max_workers=jobs) as executor:
        for work_id, source, author in WORKS:
            title, chapters, source_sentences = parse_source(source_path(work_id))
            tokens = defaultdict(list)
            for matched in executor.map(lambda chunk: analyze_chunk(chunk, dictionary, voice), chunks(source_sentences)):
                for index, token in matched:
                    tokens[index].append(token)
            stats = Counter()
            original = []
            corrected = []
            for index, sentence in enumerate(source_sentences):
                candidates = tokens[index]
                row = compile_sentence(sentence, candidates, stats)
                original.append(row)
                repairs = []
                for token in candidates:
                    overlaps = [mark for mark in sentence.ruby
                                if mark.start < token.end and token.start < mark.end]
                    if overlaps and (repair := crossing_reading(sentence, token, overlaps)):
                        repairs.append(repair)
                corrected.append(compile_sentence(sentence, candidates + repairs, Counter()) if repairs else row)
            # Keep source rows and their layout flags even for isolated graphical marks.
            stats["untyped_rows"] = sum(not any(unit["keys"] for unit in row["units"]) for row in original)
            print(f"{work_id}: {len(chapters)} chapters, {len(original)} sentences, "
                  f"{sum(row['paragraphEnd'] for row in original)} paragraphs, "
                  f"{sum(len(row['text']) for row in original)} characters, "
                  f"{stats['source_ruby']} source ruby, {stats['untyped_han']}/{stats['han']} untyped Han, "
                  f"{stats['untyped_rows']} visual-only rows", flush=True)
            first = {"id": work_id, "revision": 1, "target": "ja", "title": title, "author": author,
                     "source": source, "level": "literature", "chapters": chapters, "sentences": original}
            works.append(first)
            if corrected != original:
                remaining = sum(len(HAN.findall(unit["text"])) for row in corrected
                                for unit in row["units"] if not unit["keys"])
                print(f"{work_id} revision 2: {remaining}/{stats['han']} untyped Han", flush=True)
                works.append({**first, "revision": 2, "sentences": corrected})
            revised = apply_reviewed_readings(corrected, source_sentences, reviewed[work_id])
            remaining = sum(len(HAN.findall(unit["text"])) for row in revised
                            for unit in row["units"] if not unit["keys"])
            if remaining:
                raise ValueError(f"{work_id} revision 3 still contains {remaining} untyped Han")
            print(f"{work_id} revision 3: {remaining}/{stats['han']} untyped Han", flush=True)
            works.append({**first, "revision": 3, "sentences": revised})
    return works


def cached_works(voice, dictionary, cache, jobs):
    digest = hashlib.sha256()
    executable = shutil.which("open_jtalk")
    if executable is None:
        raise FileNotFoundError("open_jtalk is required to compile the Japanese works")
    inputs = [Path(__file__), REVIEWED_READINGS, Path(executable), voice]
    inputs.extend(source_path(work_id) for work_id, _, _ in WORKS)
    inputs.extend(Path(dictionary) / name for name in ("sys.dic", "unk.dic", "char.bin", "matrix.bin"))
    for path in inputs:
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    cache.mkdir(parents=True, exist_ok=True)
    entry = cache / (digest.hexdigest() + ".json")
    if entry.is_file():
        print(f"Reusing structured works from {entry.name}", flush=True)
        return json.loads(entry.read_text(encoding="utf-8"))
    works = compile_works(voice, dictionary, jobs)
    with tempfile.NamedTemporaryFile(dir=cache, encoding="utf-8", mode="w", delete=False) as out:
        path = Path(out.name)
        try:
            json.dump(works, out, ensure_ascii=False, separators=(",", ":"))
            out.write("\n")
            out.close()
            os.replace(path, entry)
        finally:
            path.unlink(missing_ok=True)
    return works
