"""Pure, bounded updates of a successful request or a pending snapshot choice."""

import json
import re
import unicodedata as ud

ORDINALS = ("الاول", "الثاني", "الثالث", "الرابع")
PRODUCTS = {
    "auto": r"\b(?:car|auto|vehicle)s?\b|سيار[ةهات]+",
    "personal": r"\bpersonal\b|شخصي",
    "mortgage": r"mortgage|عقاري",
}


def amendment(q, locations):
    """Only consume the full fragment. Unrecognised trailing words matter."""
    text = re.sub(r"[?؟!.,،]+$", "", q).strip()
    text = re.sub(
        r"^(?:and |what about (?:the )?|how about (?:the )?|instead |طيب |وماذا عن |و(?:في |ب)?|بالنسبة ل|في )",
        "",
        text,
    ).strip()
    if m := re.fullmatch(
        r"(?:q\s*([1-4])|(?:ال)?ربع (الاول|الثاني|الثالث|الرابع))(?: (20\d\d))?", text
    ):
        quarter = m[1] or str(ORDINALS.index(m[2]) + 1)
        return "quarter", (quarter, m[3])
    if re.fullmatch(r"(?:in )?(?:20|19)\d\d", text):
        return "year", text[-4:]
    if re.fullmatch(
        r"(?:use |the |use the |استخدم |حسب )?(?:snapshot|اللقط[هة]|تاريخ اللقط[هة])",
        text,
    ):
        return "snapshot", True
    if re.fullmatch(
        r"(?:in |reply in )?(?:english|arabic|بالعربي[هة]?|بالانجليزي[هة]?)", text
    ):
        return "language", "ar" if re.search("arabic|عربي", text) else "en"
    if re.fullmatch(r"yes(?: please)?|نعم|ايوا|ايوه|ايه|تمام|موافق", text):
        return "accept", True
    if re.fullmatch(r"no(?: thanks)?|cancel|لا|الغاء|الغ", text):
        return "cancel", True
    if len(locations) == 1:
        raw = next(iter(locations.values()))
        if text in (raw, "in " + raw, "ب" + raw, "منطقة " + raw, "منطقه " + raw):
            return "region", raw
    for value, pattern in PRODUCTS.items():
        if re.fullmatch(
            r"(?:(?:ال)?تمويل )?(?:ال)?(?:" + pattern + r")(?: loans?| financing)?",
            text,
        ):
            return "product", value
    return None


def history(state):
    try:
        data = json.loads(state) if state and len(state) < 12000 else {}
        return data if isinstance(data, dict) else {}
    except (ValueError, RecursionError):
        return {}


def revise(previous, change, lang, neutral):
    record = previous.get("pending", previous)
    action = record["action"]
    if neutral:
        lang = record["language"]
    key, value = change
    if key == "accept":
        if "pending" not in previous:
            raise ValueError
        key = "snapshot"
    if key == "language":
        lang = value
    if action == "rag":
        topic = record["topic"]
        if key == "year":
            topic = re.sub(r"\b(?:19|20)\d\d\b", "", topic).strip() + " " + value
        elif key != "language":
            raise ValueError
        return action, {}, lang, topic
    if action not in ("compute_kpi", "aggregate", "compare_periods"):
        raise ValueError
    p = json.loads(json.dumps(record["params"]))
    if key in ("year", "quarter"):
        if "as_of" in p or action == "compare_periods":
            raise ValueError
        old = p.get("period", "")
        if key == "quarter":
            quarter, year = value
            if not year and not re.fullmatch(r"20\d\d(?:-Q[1-4])?", old):
                raise ValueError
            p["period"] = (year or old[:4]) + "-Q" + quarter
        elif not old or re.fullmatch(r"(?:19|20)\d\d(?:-Q[1-4])?", old):
            p["period"] = value + old[4:]
        else:
            raise ValueError
    elif key in ("region", "product"):
        filters = p.setdefault("filters", {})
        if key == "region":
            filters.pop("exclude_region", None)
            if p.get("group_by") == "region":
                p.pop("group_by")
        filters[key] = [value]
    elif key == "snapshot":
        if p.get("metric") != "npl_ratio" and p.get("dataset") != "financing":
            raise ValueError
        p.pop("period", None)
        p.pop("as_of", None)
    return action, p, lang, ""


def historical_snapshot(p):
    if p.get("metric") != "npl_ratio" and p.get("dataset") != "financing":
        return False
    return any(k in p and p[k] != "2026-06-30" for k in ("period", "as_of"))


def policy_intent(q):
    if not re.search(
        r"complaint|dispute|card|loan|bank|payment|fee|fraud|financ|kpi|sla|npl|handbook|policy|exchange rate|currency|transaction|risk|شكو|شكاو|بطاق|تحويل|احتيال|تمويل|تعثر|نسب|مؤشر|سداد|رسوم|اعتراض|بنك|صرف|سياس|مخاطر",
        q,
    ):
        return False
    if re.search(
        r"average|actual|compliance|how many complaints|متوسط|فعلي|التزام|كم عدد الشكاو",
        q,
    ):
        return False
    return bool(
        re.search(
            r"مهل[ةه]|deadline|how many days|how long (?:does|can|may|do|is)|كم (?:يوم|مد[ةه])|"
            r"تعريف|definition|how is .* calculated|سعر (?:صرف|تحويل)|exchange rate|conversion rate|"
            r"دليل المؤشرات|handbook|what (?:is|was) the (?:maximum |minimum )?(?:threshold|limit)",
            q,
        )
    )


def norm(s):
    s = ud.normalize("NFKC", s).casefold()
    return " ".join(
        "".join(
            str(ud.decimal(c)) if c.isdecimal() else c
            for c in s
            if ud.category(c) not in ("Mn", "Cf")
        )
        .translate(str.maketrans("أإآیى٫٪", "ااايي.%", "ـ"))
        .split()
    )


def language(q):
    if re.search(r"\b(in arabic|بالعربي[هة]?)\b", q):
        return "ar"
    if re.search(r"\b(in english|بالانجليزي[هة]?)\b", q):
        return "en"
    if re.match(r"(how|tell|what|show|did|when|is|compare|does|are|which|can)\b", q):
        return "en"
    if re.match(r"(ما|هل|كم|وش|متي|كيف|ابغي|احسب|قارن)\b", q):
        return "ar"
    return (
        "ar"
        if len(re.findall("[ء-ي]", q)) > len(re.findall("[a-z]", q)) * 0.65
        else "en"
    )


def places(text):
    # An LLM may translate a place. Require independent evidence for each alias.
    aliases = [
        r"الرياض|riyadh",
        r"تبوك|tabuk|tabouk",
        r"عسير|aseer|asir",
        r"القصيم|(?:al )?qassim|qaseem",
        r"مك[هة](?: المكرم[هة])?|makkah|mecca",
        r"المدين[هة](?: المنور[هة])?|medina|madinah",
        r"(?:المنطق[هة] )?الشرقي[هة]|eastern (?:province|region)",
    ]
    return {
        i: m[0] for i, pattern in enumerate(aliases) if (m := re.search(pattern, text))
    }
