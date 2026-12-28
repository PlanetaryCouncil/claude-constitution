"""One definition of "sentence", shared by build_diff.py and number_constitution.py.

A sentence ends at . ! or ? (plus any closing quotes, brackets or asterisks) followed by
a space and a capital letter. Every list item starts a new one. A bold label that opens a
paragraph or list item ("**Pluralism**. ...") belongs to the sentence after it.
"""
import re

MARK = re.compile(r"\s*(?:\* |\d+\. )")          # list marker
LABEL = re.compile(r"\*\*[^*]+[^*.!?]\*\*[.:]?\s+")
END = re.compile(r"[.!?][”\"’)*\]]*\s+(?=[“\"‘(\[*]*[A-Z])")


def split(line):
    """(list marker, [sentences]) for one line of the file; joined with single spaces they give the line back."""
    m = MARK.match(line)
    head = m[0] if m else ""
    body = line[len(head):].rstrip()
    label = LABEL.match(body)
    cuts = [0] + [b.end() for b in END.finditer(body, label.end() if label else 0)]
    parts = [body[a:b].strip() for a, b in zip(cuts, cuts[1:] + [len(body)])]
    assert " ".join(parts) == body, line
    return head, parts
