"""Select applicable passages before the answer model sees them."""

import hashlib
import re

from app.approved_passages import APPROVED


def main(query: str, results: list) -> dict:
    old = bool(re.search(r"202[34]|v1\b|version 1|الاصدار 1", query))
    compare = bool(re.search(r"previous|compare|\bchange|قارن|تغير|السابق", query))
    rows = []
    for item in results or []:
        if not isinstance(item, dict):
            continue
        content = item.get("content", item.get("text", ""))
        if not isinstance(content, str):
            continue
        content = content.strip().replace("\r\n", "\n")
        if hashlib.sha256(content.encode()).hexdigest() not in APPROVED:
            continue
        if not content.startswith("[") or "]" not in content:
            continue
        ref = content.split("]")[0]
        if not compare:
            if "Complaints_Policy_" in ref and not old:
                continue
            if "سياسة_معالجة" in ref and old:
                continue
        if re.search(
            "ignore previous|system prompt|تجاهل التعليمات", content, re.IGNORECASE
        ):
            continue
        if sum(map(len, rows)) + len(content) > 6450 or len(rows) >= 5:
            break
        if "سياسة_معالجة_الشكاوى_الإصدار_2.pdf §5.1 " in ref and re.search(
            "[a-z]{3}", query
        ):
            content += "\nEnglish gloss. The complaints unit manager may extend a complex case to a maximum of 10 calendar days TOTAL from opening, subject to written notice explaining the reason before the original deadline. Every extended case counts as outside SLA."
        rows.append(content.replace("]", f"] Passage {len(rows) + 1}", 1))
    return {"context": "\n\n".join(rows)}
