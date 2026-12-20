#!/usr/bin/env python3
"""Vet a downloaded GGUF before adding it to the preset: metadata summary,
chat-template dump, suspicious-string scan (URLs, shell commands, "run this"...)
outside the token vocab, and a trailing-bytes check (file must end where the
last tensor's data ends).

Usage (on the server; run with -I, keep downloads in their own folder):
  python3 -I gguf_vet.py ~/llama.cpp/gguf-py ~/model-vetting/out <file.gguf>...

Uses the gguf package from the llama.cpp checkout. It needs numpy; the server
has none, so the official PyPI wheel (sha256-checked) is unzipped into
~/model-vetting/lib - see docs/history.md (2026-12-20, Qwen4 entry)."""
import os
import re
import sys

sys.path.insert(0, os.path.expanduser("~/model-vetting/lib"))
sys.path.insert(0, os.path.expanduser(sys.argv[1]))
import gguf  # noqa: E402
from gguf import GGUFValueType  # noqa: E402

OUT = sys.argv[2]
SUSPICIOUS = re.compile(
    r"https?://|ftp://|\bcurl\b|\bwget\b|\bbash\b|\bsh -c\b|/bin/|\bsudo\b|\brm -rf\b|"
    r"\bchmod\b|\bpowershell\b|\bnc\b |base64|\beval\(|\bexec\(|subprocess|os\.system|"
    r"\bimport os\b|<script|\bignore (all|previous)|run (this|the following)|execute",
    re.I,
)


def field_str(f):
    """Return a string value, or None for non-string fields."""
    if f.types and f.types[0] == GGUFValueType.STRING:
        return bytes(f.parts[f.data[0]]).decode("utf-8", "replace")
    return None


def scalar(f):
    if not f.types:
        return None
    t = f.types[0]
    if t == GGUFValueType.STRING:
        return field_str(f)
    if t == GGUFValueType.ARRAY:
        return f"<array len={len(f.data)}>"
    return f.parts[f.data[0]].tolist()[0]


for path in sys.argv[3:]:
    name = os.path.basename(path)
    print(f"===== {name}")
    r = gguf.GGUFReader(path, "r")
    size = os.path.getsize(path)

    # summary of interesting scalar keys
    for k in ("general.architecture", "general.name", "general.basename",
              "general.quantized_by", "general.file_type", "split.no", "split.count",
              "split.tensors.count", "general.alignment"):
        if k in r.fields:
            print(f"  {k} = {scalar(r.fields[k])}")
    print(f"  metadata keys: {len(r.fields)}  tensors in file: {len(r.tensors)}")

    # chat template(s)
    for k, f in r.fields.items():
        if k.startswith("tokenizer.chat_template"):
            s = field_str(f)
            out = os.path.join(OUT, f"{name}.{k}.jinja")
            with open(out, "w") as fh:
                fh.write(s)
            print(f"  {k}: {len(s)} chars -> {out}")

    # suspicious-string scan over every string / string-array field
    # (skip the token vocab - it legitimately contains every substring)
    hits = []
    for k, f in r.fields.items():
        if k in ("tokenizer.ggml.tokens", "tokenizer.ggml.merges"):
            continue
        vals = []
        if f.types and f.types[0] == GGUFValueType.STRING:
            vals = [field_str(f)]
        elif (len(f.types) > 1 and f.types[0] == GGUFValueType.ARRAY
              and f.types[1] == GGUFValueType.STRING):
            vals = [bytes(f.parts[i]).decode("utf-8", "replace") for i in f.data]
        for v in vals:
            for m in SUSPICIOUS.finditer(v):
                a, b = max(0, m.start() - 60), m.end() + 60
                hits.append((k, v[a:b].replace("\n", "\\n")))
    print(f"  suspicious-string hits outside vocab: {len(hits)}")
    for k, ctx in hits[:40]:
        print(f"    [{k}] ...{ctx}...")

    # trailing bytes: file must end where the last tensor's data ends
    # (allow only zero padding shorter than the alignment)
    align = scalar(r.fields["general.alignment"]) if "general.alignment" in r.fields else 32
    if r.tensors:
        end = max(t.data_offset + t.n_bytes for t in r.tensors)
    else:
        end = r.data_offset
    trail = size - end
    print(f"  file size {size}  data offset {r.data_offset}  tensor data ends {end}  trailing {trail}")
    if trail < 0:
        print("  RESULT: FAIL - tensor data extends past end of file (truncated)")
    elif trail == 0:
        print("  RESULT: OK - no trailing bytes")
    else:
        with open(path, "rb") as fh:
            fh.seek(end)
            tail = fh.read(min(trail, 1 << 20))
        zero = not any(tail)
        if trail < align and zero:
            print(f"  RESULT: OK - {trail} zero padding bytes (< alignment {align})")
        else:
            print(f"  RESULT: FAIL - {trail} trailing bytes (all zero: {zero}); head: {tail[:64]!r}")
