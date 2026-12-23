"""Read the original private fixtures as data, never execute or overwrite them."""

import ast
import hashlib
import json
import re
import unicodedata
from pathlib import Path


def cases():
    tree = ast.parse(Path("eval_official.py").read_text())
    return next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and n.targets[0].id == "TESTS"
    )


def normalize(text):
    text = (
        unicodedata.normalize("NFKC", text).lower().replace("×", "x").replace("°", "")
    )
    text = re.sub(r"(?<!\w)(\d+ mm)\1(?!\w)", r"\1 \1", text)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    return re.sub(r"[^\w.+]+", " ", text).strip()


def matches(chunk, phrase):
    # No matching IP 20 in IP) 2014, or 0 mm in 200 mm.
    return bool(
        re.search(
            r"(?<!\w)" + re.escape(normalize(phrase)) + r"(?!\w)", normalize(chunk)
        )
    )


def ranks(chunks, case):
    return [
        next(
            (i for i, c in enumerate(chunks, 1) if any(matches(c, p) for p in group)),
            None,
        )
        for group in case.get("evidence_groups", [])
    ]


def summary(rows):
    scores = [max(r) if all(r) else None for r in rows if r]
    return {
        **{
            f"hit@{k}": sum(bool(i and i <= k) for i in scores) / len(scores)
            for k in (1, 3, 5)
        },
        "mrr": sum(1 / i for i in scores if i) / len(scores),
    }


if __name__ == "__main__":
    files = sorted(Path(".").glob("*baseline*.json"))
    data = {
        "sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                *files,
                Path("boschq.pdf"),
                Path("eval.py"),
                Path("eval_official.py"),
            ]
        }
    }
    for p in files:
        old = json.loads(p.read_text())
        rows = []
        for r, q in zip(old["results"], cases(), strict=True):
            assert r["id"] == q["id"] and r["question"] == q["question"]
            rows.append(ranks([c["text"] for c in r["retrieved_chunks"]], q))
        data[p.name] = {
            "reported": old["metrics"],
            "group_ranks": rows,
            "rescored": summary(rows),
        }
    print(json.dumps(data, indent=2))
