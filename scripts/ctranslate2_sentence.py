#!/usr/bin/env python3
"""Run one offline Marian/OPUS-MT sentence for the desktop companion."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--model", type=Path)
    args = parser.parse_args()

    import ctranslate2
    import sentencepiece

    if args.version:
        script = sha256(Path(__file__).read_bytes()).hexdigest()
        print(f"CTranslate2 {ctranslate2.__version__} / SentencePiece {sentencepiece.__version__} / Runner {script}")
        return
    if args.model is None:
        parser.error("--model is required")
    data = sys.stdin.buffer.read(769)
    if not data or len(data) > 768:
        raise ValueError("invalid translation input size")
    source = sentencepiece.SentencePieceProcessor(model_file=str(args.model / "source.spm"))
    target = sentencepiece.SentencePieceProcessor(model_file=str(args.model / "target.spm"))
    tokens = source.encode(data.decode("utf-8"), out_type=str)
    if not tokens:
        raise ValueError("invalid translation token count")
    config = json.loads((args.model / "config.json").read_text(encoding="utf-8"))
    if "typologue_source_tag" in config:
        tag = config["typologue_source_tag"]
        vocabulary = args.model / "shared_vocabulary.json"
        if not vocabulary.is_file():
            vocabulary = args.model / "source_vocabulary.json"
        if not isinstance(tag, str) or tag not in json.loads(vocabulary.read_text(encoding="utf-8")):
            raise ValueError("translation source tag is missing from the input vocabulary")
        tokens.insert(0, tag)
    if len(tokens) > 512:
        raise ValueError("invalid translation token count")
    translator = ctranslate2.Translator(
        str(args.model), device="cpu", compute_type="int8", inter_threads=1, intra_threads=2,
    )
    output = translator.translate_batch([tokens], max_input_length=0, max_decoding_length=512)
    pieces = output[0].hypotheses[0]
    if not pieces or len(pieces) >= 512:
        raise ValueError("translation exceeded its decoding budget")
    sys.stdout.buffer.write(target.decode(pieces).encode("utf-8"))


if __name__ == "__main__":
    main()
