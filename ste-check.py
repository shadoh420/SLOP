"""Checks a Markdown guide against the ASD-STE100 rules a script can check (not the approved-word dictionary):
sentence length (procedural, in numbered/bulleted steps: 20 words; descriptive: 25), paragraph length (6 sentences),
and a short list of common unapproved words with their approved alternatives.
Usage: python ste_check.py GUIDE.md"""
import re
import sys

UNAPPROVED = {  # word: approved alternative (ASD-STE100 issue 8 dictionary entries known to the author)
    "press": "push", "choose": "select", "enable": "set to on / start", "disable": "set to off / stop",
    "ensure": "make sure", "allow": "let", "allows": "lets", "appear": "show / come into view", "appears": "shows",
    "display": "show", "displays": "shows", "contain": "have / hold", "contains": "has", "include": "have",
    "includes": "has", "begin": "start", "navigate": "go", "should": "(state as an instruction)", "want": "(remove)",
    "via": "through", "approximately": "approximately is approved; prefer a number", "utilize": "use",
    "required": "necessary", "require": "is necessary", "need": "necessary", "needs": "is necessary",
    "launch": "start", "hover": "move the pointer on", "toggle": "set on or off", "hit": "push",
}


def sentences(text):
    text = re.sub(r"`[^`]*`", "X", text)
    return [s for s in re.split(r"(?<=[.!?:])\s+", text.strip()) if s]


def words(s):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'+-]*", s)


def main(path):
    problems = 0
    paragraph = []
    for number, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.rstrip("\n")
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "|")):
            if len(paragraph) > 6:
                print(f"{path}:{number}: paragraph of {len(paragraph)} sentences (max 6)")
                problems += 1
            paragraph = []
            continue
        step = bool(re.match(r"\s*(\d+\.|-)\s", line))
        body = re.sub(r"^\s*(\d+\.|-)\s+", "", line)
        for s in sentences(body):
            n = len(words(s))
            limit = 20 if step else 25
            if n > limit:
                print(f"{path}:{number}: {n} words (max {limit}): {s}")
                problems += 1
            if not step:
                paragraph.append(s)
            for w in words(s):
                if w.lower() in UNAPPROVED and not w.isupper():
                    print(f"{path}:{number}: '{w}' -> {UNAPPROVED[w.lower()]}")
                    problems += 1
    print(f"{problems} problems")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(1 if main(sys.argv[1]) else 0)
