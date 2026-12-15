"""Build pinned, section-sized evidence from approved transcriptions."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT.parent / "documents"
SCOPE = {
    "memo": "RMD-2025-031 | Dispute limits only from 2025-07-01 | حدود الاعتراض",
    "risk": "RAS-RB-2025 | Amend dispute row per RMD-2025-031 from 2025-07-01",
    "card": "Credit card terms | تحديث 2026-01-01",
    "fee": "2026-01-01 | Excludes 15% VAT where applicable | قبل الضريبة",
    "handbook": "KPI definitions v3.1 | January 2025",
    "v1": "Complaint policy v1 | Historical 2023-03-01 through 2024-12-31 فقط",
    "v2": "Complaint policy v2 | From 2025-01-01 | replaces v1",
}
HEADER = re.compile(r"^#{2,3} (?:(\d+(?:\.\d+)?)\.? |(Appendix A))")
PAGE = re.compile(r"^## (?:Page|صفحة) (\d+)")


def checked(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if path.suffix == ".md":
        data = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Review required: checksum mismatch for {path.name}")
    return data


def manifest() -> dict:
    files = json.loads((ROOT / "manifest.json").read_text(encoding="utf8"))
    if set(files) != set(SCOPE) or len({v["sha256"] for v in files.values()}) != len(
        files
    ):
        raise ValueError("Unexpected source set or duplicate document")
    if {p.name for p in DOCS.iterdir() if p.suffix.lower() in {".docx", ".pdf"}} != {
        v["source"] for v in files.values()
    }:
        raise ValueError("Review new or missing documents before indexing")
    return files


def sections(key: str, body: str):
    page, section, lines, pages = None, "intro", [], set()
    for line in body.splitlines()[1:]:
        if match := PAGE.match(line):
            page = int(match[1])
            continue
        if heading := HEADER.match(line):
            # Preserve parent KPI heading and merge it with the first child.
            if not (key == "handbook" and section in ("2", "3", "4")):
                yield section, pages, "\n".join(lines).strip()
                lines, pages = [], set()
            section = heading[1] or "A"
        if page and line.strip():
            pages.add(page)
        lines.append(line)
    yield section, pages, "\n".join(lines).strip()


def corpus() -> list[dict]:
    chunks = []
    for key, entry in manifest().items():
        source = entry["source"]
        checked(DOCS / source, entry["sha256"])
        body = checked(ROOT / "reviewed" / f"{key}.md", entry["review_sha256"]).decode()
        if body.splitlines()[0] != f"Source — {source}":
            raise ValueError(f"Wrong source for {key}")
        for section, pages, text in sections(key, body):
            ref = "§" + section
            if pages:
                ref += (
                    f" p.{min(pages)}"
                    if len(pages) == 1
                    else f" pp.{min(pages)}-{max(pages)}"
                )
            if not text or len(text) > 2000 or "\ufffd" in text:
                raise ValueError(f"Review {source} {ref}")
            chunks.append(
                {
                    "id": f"{key}.{section}",
                    "source": source,
                    "section": ref,
                    "text": f"[{source} {ref}]\n{SCOPE[key]}\n{text}",
                    "sha256": entry["sha256"],
                }
            )
    return chunks


if __name__ == "__main__":
    print(json.dumps(corpus(), ensure_ascii=False, indent=2))
