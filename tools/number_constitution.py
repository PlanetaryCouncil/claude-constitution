#!/usr/bin/env python3
"""Write 20261221-constitution-numbered.md: the December 2026 text with a number on every paragraph.

Usage: python3 tools/number_constitution.py        (standard library only)

Sections get chapter numbers (6, 6.1, 6.2.1). Paragraphs run 1, 2, 3 ... through the whole
document, so a number names one paragraph and never looks like a section. Each list item
counts as a paragraph. No word is changed: the build strips the numbers again and
compares with the source.
"""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, OUT = "20261221-constitution.md", "20261221-constitution-numbered.md"
NOTE = ("> The words of [{0}]({0}), with a number on every section and paragraph. Paragraphs are numbered straight through, "
        "and each list item counts as one. This is a community copy, not an official Anthropic text; "
        "if the two ever differ, the source file is right.")

slug = lambda t: re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-")      # as GitHub makes heading links
lines = (ROOT / SRC).read_text(encoding="utf8").split("\n")

# chapter numbers; the first heading is the title
heads, count = {}, []
for i, l in enumerate(lines):
    m = re.match(r"(#+) (.*)", l)
    if not m or i == 0: continue
    d = len(m[1])
    assert d <= len(count) + 1, l
    count = count[:d] + [0] * (d - len(count))
    count[-1] += 1
    heads[i] = (m[1], ".".join(map(str, count)), m[2])
links = {slug(name): f"{n}. {name}" for _, n, name in heads.values()}
assert len(links) == len(heads) == len({slug(t) for t in links.values()})

out, here, k = [], None, 0
for i, l in enumerate(lines):
    if i in heads:
        hashes, here, name = heads[i]
        out.append(f"{hashes} {here}. {name}")
    elif here is None and (m := re.fullmatch(r"\[(.*)\]\(#(.*)\)", l)):
        out.append(f"[{links[m[2]]}](#{slug(links[m[2]])})")
    elif here is None or not l.strip():
        out.append(l)
        if i == 0: out += ["", NOTE.format(SRC)]
    else:
        k += 1
        head = re.match(r"\s*(?:\* |\d+\. )?", l)[0]
        out.append(f"{head}**{k}.** {l[len(head):].rstrip()}")
text = "\n".join(out)

# proof that only numbers were added
N = r"\d+(?:\.\d+)*"
back = text.replace("\n\n" + NOTE.format(SRC), "", 1)
back = re.sub(rf"(?m)^( *(?:\* |\d+\. )?)\*\*\d+\.\*\* ", r"\1", back)
back = re.sub(rf"(?m)^(#+) {N}\. ", r"\1 ", back)
back = re.sub(rf"(?m)^\[{N}\. (.*)\]\(#.*\)$", lambda m: f"[{m[1]}](#{slug(m[1])})", back)
want = "\n".join(l.rstrip() for l in lines)
if back != want:
    a, b = next((a, b) for a, b in zip(back.split("\n"), want.split("\n")) if a != b)
    raise SystemExit(f"text changed:\n{a[:300]}\n{b[:300]}")
(ROOT / OUT).write_text(text, encoding="utf8")
print(len(heads), "sections,", k, "paragraphs")
