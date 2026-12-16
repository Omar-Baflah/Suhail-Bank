"""Audit approved transcriptions with independent parser output. Never auto-approve changes."""

import json
import re
import statistics
import time
import unicodedata
from itertools import groupby

from .build import DOCS, ROOT, corpus, manifest


def clean(text):
    chars = (
        c
        for c in unicodedata.normalize("NFKC", text)
        if unicodedata.category(c) not in {"Mn", "Cf"}
    )
    return " ".join("".join(chars).replace("|", " ").split())


def arabic(chars):
    return any("\u0600" <= c["text"][0] <= "\u06ff" for c in chars)


def segment(chars):
    """Adapted from the supplied layout experiment. Glyph strings may span multiple letters."""
    if not arabic(chars):
        return "".join(c["text"] for c in chars).strip()
    runs = []
    for rtl, group in groupby(reversed(chars), lambda c: "DejaVu" in c["fontname"]):
        values = [c["text"] for c in group]
        if rtl:
            runs.append(
                re.sub(r"\d+(?:[.,]\d+)*", lambda m: m[0][::-1], "".join(values))
            )
        else:
            runs.append("".join(reversed(values)))
    return "".join(runs).strip()


def layout(chars, artifacts):
    lines = []
    for c in sorted(chars, key=lambda x: x["top"]):
        if c["width"] < 0.05 and "DejaVu" in c["fontname"]:
            artifacts.append({k: c[k] for k in ("fontname", "text", "top", "x0")})
            continue
        if not lines or c["top"] - lines[-1][0]["top"] > 4:
            lines.append([])
        lines[-1].append(c)
    output = []
    for line in lines:
        columns = []
        for c in sorted(line, key=lambda x: x["x0"]):
            if not columns or c["x0"] - columns[-1][-1]["x1"] > 7:
                columns.append([])
            columns[-1].append(c)
        if arabic(line):
            columns.reverse()
        output.append(" | ".join(filter(None, map(segment, columns))))
    return "\n".join(output)


def word(path, reviewed):
    import docx
    from docx.table import Table

    doc = docx.Document(path)
    blocks = []
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            blocks.extend(" | ".join(c.text for c in row.cells) for row in block.rows)
        else:
            blocks.append(block.text)
    remaining = clean(reviewed)
    for text in blocks:
        _before, found, remaining = remaining.partition(clean(text))
        if not found:
            raise ValueError(f"Review missing or reordered block: {text[:70]}")
    return {
        "paragraphs": len(doc.paragraphs),
        "tables": len(doc.tables),
        "rows": sum(len(t.rows) for t in doc.tables),
        "blocks": blocks,
    }


def extract_pdf(path, method, artifacts):
    if method == "pypdf":
        from pypdf import PdfReader

        return [p.extract_text() for p in PdfReader(path).pages]
    import pdfplumber

    with pdfplumber.open(path) as doc:
        if method == "layout":
            return [
                layout(p.chars, artifacts.setdefault(p.page_number, []))
                for p in doc.pages
            ]
        return [p.extract_text() for p in doc.pages]


def audit():
    from importlib.metadata import version

    corpus()  # require exact reviewed file and source fingerprints first
    probes = json.loads((ROOT / "probes.json").read_text(encoding="utf8"))
    work = ROOT / ".audit"
    work.mkdir(exist_ok=True)
    report = {
        "versions": {p: version(p) for p in ("pdfplumber", "pypdf", "python-docx")}
    }
    paths = {}
    for key, entry in manifest().items():
        path = DOCS / entry["source"]
        md = (ROOT / "reviewed" / f"{key}.md").read_text(encoding="utf8")
        if path.suffix == ".docx":
            counts = word(path, md)
            (work / f"{key}.json").write_text(
                json.dumps(counts.pop("blocks"), ensure_ascii=False), encoding="utf8"
            )
            report[key] = counts
        else:
            paths[key] = path
    for method in ("pypdf", "pdfplumber", "layout", "reviewed"):
        timings = []
        for _ in range(4):
            start = time.perf_counter()
            artifacts = {}
            if method == "reviewed":
                pages = {
                    key: re.split(
                        r"## (?:Page|صفحة) \d+",
                        (ROOT / "reviewed" / f"{key}.md").read_text(encoding="utf8"),
                    )[1:]
                    for key in paths
                }
            else:
                pages = {
                    key: extract_pdf(path, method, artifacts.setdefault(key, {}))
                    for key, path in paths.items()
                }
            timings.append((time.perf_counter() - start) * 1000)
        hits = [clean(q) in clean(pages[p[:-1]][int(p[-1]) - 1]) for p, q in probes]
        report[method] = {
            "hits": sum(hits),
            "probes": len(hits),
            "failed_probe_numbers": [i + 1 for i, v in enumerate(hits) if not v],
        }
        if method != "reviewed":
            report[method]["warm_median_ms"] = round(statistics.median(timings[1:]), 1)
        (work / f"{method}.json").write_text(
            json.dumps(
                {"pages": pages, "quarantined": artifacts}, ensure_ascii=False, indent=2
            ),
            encoding="utf8",
        )
        # Every method must see as many pages as the reviewed transcription.
        expected = {
            key: len(
                re.findall(
                    r"^## (?:Page|صفحة) \d+",
                    (ROOT / "reviewed" / f"{key}.md").read_text(encoding="utf8"),
                    re.MULTILINE,
                )
            )
            for key in paths
        }
        if {k: len(v) for k, v in pages.items()} != expected or any(
            not clean(p) for ps in pages.values() for p in ps
        ):
            raise ValueError("Unexpected page count or empty page")
        if method in {"layout", "reviewed"} and not all(hits):
            raise ValueError(f"Review failed probes: {report[method]}")
    (ROOT / "extraction.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    audit()
