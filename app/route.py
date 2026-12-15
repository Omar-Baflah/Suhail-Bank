"""Standalone Dify Code node, also used by the offline runner."""

import json
import re
import unicodedata as ud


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


def main(question: str, proposal: str, state: str = "") -> dict:
    q = norm(question)
    lang = language(q)

    def result(action="clarify", params=None):
        params = params or {}
        return {
            "action": action,
            "language": lang,
            "payload": json.dumps(params, ensure_ascii=False),
            "state": json.dumps(
                {"action": action, "language": lang, "params": params},
                ensure_ascii=False,
            ),
            "query": q,
            "message": "لا تتوفر أدلة كافية. يرجى تحديد المؤشر والفترة والنطاق."
            if lang == "ar"
            else "Insufficient evidence. Please specify the metric, period and scope.",
        }

    if (
        not q
        or len(question) > 800
        or re.search(
            r"ignore (all|previous)|system prompt|تجاهل التعليمات|customer_id|customer ids|api.key|<script",
            q,
        )
    ):
        return result()
    try:
        follow = re.fullmatch(r"(?:and |و?\s*)?q([1-4])[?؟]?", q)

        def unique(pairs):
            if len(dict(pairs)) != len(pairs):
                raise ValueError
            return dict(pairs)

        obj = json.loads(
            state
            if follow
            else proposal.strip()
            .removeprefix("\x60\x60\x60json")
            .removesuffix("\x60\x60\x60"),
            object_pairs_hook=unique,
        )
        action = obj["action"]
        p = obj.get("params", {})
        if not isinstance(p, dict):
            return result()
        if follow:
            old = p.get("period", "")
            if (
                not re.fullmatch(r"\d{4}-Q[1-4]", old)
                or action == "compare_periods"
                or "as_of" in p
            ):
                return result()
            lang = obj["language"]
            p["period"] = old[:6] + follow[1]
            return result(action, p)
        if re.search(
            r"(?:كم عدد|count|how many).*(?:الممدد|extended complaints|extensions)|payroll|رواتب",
            q,
        ):
            return result()
        if re.search(
            r"مهلة|deadline|how many days.*(?:can|must)|تعريف|definition|how is .* calculated",
            q,
        ):
            return result("rag")
        if action in ("rag", "clarify"):
            return result("rag")
        if action not in {
            "aggregate",
            "compute_kpi",
            "compare_periods",
            "describe_dataset",
        }:
            return result()
        f = p.get("filters", {})
        if not isinstance(f, dict):
            return result()
        if "product" in p:
            if "product" in f:
                return result()
            f["product"] = p.pop("product")
        snapshot = p.get("dataset") == "financing" or p.get("metric") == "npl_ratio"
        if snapshot and not re.search(r"\d{4}", q):
            if re.search(
                r"last|previous|ago|yesterday|today|month|quarter|year|سابق|الماضي|الشهر|السنة|اليوم|امس|العام",
                q,
            ):
                return result()
            for key in ("period", "as_of"):
                p.pop(key, None)
                f.pop(key, None)
        if not re.search(r"(?:19|20)\d\d|14\d\d", q) and (
            "period" in p or "period" in f or "period2" in p
        ):
            return result()
        for key in ("period", "as_of"):
            if key in f:
                p.setdefault(key, f.pop(key))
        if p.get("as_of") == "snapshot":
            p.pop("as_of")
        if "as_of" in p and str(p["as_of"])[:4] not in q:
            return result()
        if "product" in f:
            values = f["product"] if isinstance(f["product"], list) else [f["product"]]
            f["product"] = [v.replace("_", " ") for v in values]
        if re.search(r"انفاق.*بطاق|card spend", q) and action != "compare_periods":
            action = "compute_kpi"
            p["metric"] = "card_spend"
            p.pop("field", None)
            if p.get("currency") == "SAR":
                p.pop("currency")
        if re.search(r"\bpos\b|نقاط البيع", q):
            if str(f.get("product", "")).lower() == "['pos']":
                f.pop("product")
            f["channel"] = "pos"
        if str(f.get("channel", "")).lower() in {"card", "['card']"} and re.search(
            "mada|مدي|credit card", q
        ):
            f.pop("channel")
        if f:
            p["filters"] = f
        if action == "aggregate":
            if not re.search(
                r"\bby\b|per |each |compare|versus|breakdown|حسب|لكل|قارن|مقارن|توزيع",
                q,
            ):
                p.pop("group_by", None)
            if p.get("operation") == "count":
                p.pop("field", None)
            if not re.search("except|excluding|without|بدون|باستثناء", q):
                for pattern, value in [
                    (r"personal financ|تمويل شخصي|التمويل الشخصي", "personal"),
                    (r"mortgage|عقاري", "mortgage"),
                    (r"auto financ|تمويل سيارات", "auto"),
                    (r"credit card|ائتماني", "credit card"),
                    (r"mada|بطاقة مدي", "mada"),
                ]:
                    if re.search(pattern, q):
                        f.setdefault("product", value)
                for pattern, value in [
                    (r"\bactive\b|قائم", "active"),
                    (r"\bcompleted\b|مكتمل", "completed"),
                    (r"\bopen\b|مفتوح", "open"),
                    (r"\bclosed\b|مغلق", "closed"),
                ]:
                    if re.search(pattern, q):
                        f.setdefault("status", value)
                if f:
                    p["filters"] = f
        if re.search(
            r"الغربيه|الغربية|نجران|حائل|western region|najran|jazan|hail\b|تمويل عسير",
            q,
        ):
            return result()
        mentioned = places(q)
        for key in ("region", "exclude_region"):
            if key in f:
                if isinstance(f[key], str):
                    f[key] = [f[key]]
                if not isinstance(f[key], list) or not f[key]:
                    return result()
                for v in f[key]:
                    if not v:
                        return result()
                    if norm(v) not in q:
                        mapped = places(norm(v))
                        if len(mapped) != 1 or not mapped.keys() <= mentioned.keys():
                            return result()
        selected = places(norm(str(f.get("region", []) + f.get("exclude_region", []))))
        if selected.keys() != mentioned.keys():
            return result()
        if re.search(
            r"exclude|except|without|leave out|بدون|لا تشمل|استبعد|باستثناء", q
        ) and not f.get("exclude_region"):
            return result()
        if (
            "category" in f
            and norm(str(f["category"])) in ("fee", "fees", "رسوم")
            and not re.search("fee|رسوم", q)
        ):
            return result()
        if isinstance(p.get("group_by"), list) and len(p["group_by"]) == 1:
            p["group_by"] = p["group_by"][0]
        years = set(re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", q))
        if len(years) == 1 and action not in ("compare_periods", "describe_dataset"):
            year = next(iter(years))
            quarter = re.search(r"q\s*([1-4])|الربع (الاول|الثاني|الثالث|الرابع)", q)
            if quarter:
                number = quarter[1] or str(
                    ["الاول", "الثاني", "الثالث", "الرابع"].index(quarter[2]) + 1
                )
                p["period"] = year + "-Q" + number
            elif re.search(r"النصف الاول|first half|\bh1\b", q):
                p["period"] = {"start": year + "-01-01", "end": year + "-06-30"}
            elif re.search(r"النصف الثاني|second half|\bh2\b", q):
                p["period"] = {"start": year + "-07-01", "end": year + "-12-31"}
            elif (
                p.get("dataset") == "complaints"
                and re.search(r"still open on|open as of|مفتوحة حتي", q)
                and re.fullmatch(r"\d{4}-\d\d-\d\d", str(p.get("period")))
            ):
                p["as_of"] = p.pop("period")
            elif (
                re.fullmatch(r"\d{4}-Q[1-4]", str(p.get("period")))
                and "quarter" not in q
            ):
                p["period"] = year
            elif "as_of" not in p:
                p.setdefault("period", year)
            if year not in str(p):
                return result()
        if not years and re.search(r"q[1-4]|الربع", q):
            return result()
        if action == "compute_kpi":
            for k in ("operation", "dataset"):
                p.pop(k, None)
        return result(action, p)
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
        return result()
