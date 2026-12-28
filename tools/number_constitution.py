#!/usr/bin/env python3
"""Write a numbered copy of each constitution, with nothing but numbers added.

Usage: python3 tools/number_constitution.py        (standard library only)

Sections get chapter numbers (6, 6.1, 6.2.1). Paragraphs run 1, 2, 3 ... through the whole
document, so a number names one paragraph and never looks like a section. List items are
lettered under the paragraph that introduces them, and nested items are numbered under
their letter: 41, 41(A), 41(A)(1). Links to a heading get the heading's number as well, so they
keep pointing at it, and lose curly quotes, which GitHub leaves out of anchors. The build
strips the numbers again and compares with the source, byte for byte apart from those quotes.
"""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = ["20260120-constitution.md", "20261221-constitution.md"]
ITEM = r"( *)(?:\* |\d+\. )"
slug = lambda t: re.sub(r"[^\w\- ]", "", t.strip().lower()).replace(" ", "-")      # as GitHub makes heading links


def number(text):
    """(numbered text, {line in source: citation such as 41(A)(1)}, [section numbers])"""
    lines = text.split("\n")
    heads, count = {}, []
    for i, l in enumerate(lines):
        m = re.match(r"(#+) (.*)", l)
        if not m or i == 0: continue                     # the first heading is the title
        d = len(m[1])
        assert d <= len(count) + 1, l
        count = count[:d] + [0] * (d - len(count))
        count[-1] += 1
        heads[i] = (m[1], ".".join(map(str, count)), m[2])
    target = {slug(name): n for _, n, name in heads.values()}
    assert len(target) == len(heads)

    def links(l):
        def go(m):
            n = target[slug(m[1])]                       # a link to a missing heading stops the build
            return f"](#{n.replace('.', '')}-{slug(m[1])})"
        return re.sub(r"\]\(#([^)]*)\)", go, l)

    out, cite, first = [], {}, min(heads)
    para = item = nested = 0
    for i, l in enumerate(lines):
        if i in heads:
            out.append("{} {}. {}".format(*heads[i]))
            item = None                                  # a list needs an introduction in its own section
        elif i < first:
            m = re.fullmatch(r"\[.*\]\(#(.*)\)\s*", l)
            out.append(f"[{target[slug(m[1])]}. {links(l)[1:]}" if m else l)
        elif not l.strip():
            out.append(l)
        else:
            m = re.match(ITEM, l)
            if not m:
                para, item, nested = para + 1, 0, 0
                mark, cite[i + 1] = f"{para}.", str(para)
            elif not m[1]:
                item, nested = item + 1, 0
                assert item <= 26, l
                mark = f"({chr(64 + item)})"
                cite[i + 1] = f"{para}{mark}"
            else:
                assert item and m[1] == "  ", l          # one level of nesting, inside an item
                nested += 1
                mark = f"({nested})"
                cite[i + 1] = f"{para}({chr(64 + item)}){mark}"
            head = m[0] if m else ""
            out.append(f"{head}**{mark}** {links(l[len(head):])}")
    return "\n".join(out), cite, [n for _, n, _ in heads.values()]


def anchors(text):
    """The source with curly quotes taken out of its link targets."""
    return re.sub(r"\]\(#[^)]*\)", lambda m: re.sub("[’“”]", "", m[0]), text)


def strip(text):
    """The reverse of number(), written without using its tables."""
    text = re.sub(r"(?m)^\*\*\d+\.\*\* ", "", text)
    text = re.sub(r"(?m)^((?:\*|\d+\.) )\*\*\([A-Z]\)\*\* ", r"\1", text)
    text = re.sub(r"(?m)^(  \* )\*\*\(\d+\)\*\* ", r"\1", text)
    text = re.sub(r"(?m)^(#+) \d[\d.]*\. ", r"\1 ", text)
    text = re.sub(r"(?m)^\[\d[\d.]*\. ", "[", text)
    return re.sub(r"\]\(#\d+-", "](#", text)


if __name__ == "__main__":
    for name in FILES:
        source = (ROOT / name).read_bytes().decode("utf8")
        text, cite, sections = number(source)
        if strip(text) != anchors(source): raise SystemExit(name + ": something other than numbers changed")
        (ROOT / name.replace(".md", "-numbered.md")).write_bytes(text.encode("utf8"))
        print(name, len(sections), "sections,", sum("(" not in c for c in cite.values()), "paragraphs,", sum("(" in c for c in cite.values()), "list items")
