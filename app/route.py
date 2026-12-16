"""Standalone Dify Code node, also used by the offline runner."""

import json
import re

from app.context import (
    PRODUCTS,
    amendment,
    historical_snapshot,
    history,
    language,
    norm,
    places,
    policy_intent,
    revise,
)


def main(question: str, proposal: str, state: str = "") -> dict:
    q = norm(question)
    lang = language(q)

    previous = history(state)
    risk_requested = bool(
        re.search(
            r"limit|threshold|appetite|warning|breach|meet|exceed|risk|target|حد|تجاوز|انذار|مخاطر|مستهدف",
            q,
        )
    )
    hint = (
        "هل تقصد سياسة البنك أو رقمًا من البيانات؟ حدّد الموضوع والفترة إن أمكن."
        if lang == "ar"
        else "Do you mean a bank policy or a figure from the data? Which topic and period should I use?"
    )

    def result(action="clarify", params=None):
        params = params or {}
        record = {"action": action, "language": lang, "params": params}
        if risk_requested and action in ("compute_kpi", "compare_periods"):
            record["risk"] = True
        message = hint
        if action == "rag":
            record["topic"] = q
        elif action == "clarify":
            record = previous
        elif historical_snapshot(params):
            action = "snapshot"
            record = {**previous, "pending": record}
            message = (
                "المتاح للتمويل لقطة بتاريخ 30 يونيو 2026 فقط. لا يمكن استنتاج أرصدة الفترة المطلوبة منها. هل تريد استخدام اللقطة؟ اكتب «استخدم اللقطة»."
                if lang == "ar"
                else "Financing balances are available only on 30 June 2026. I can’t reconstruct that period. Reply “use snapshot” to calculate with the available balances."
            )
            period = params.get("period")
            if re.fullmatch(r"[0-9]{4}(?:-Q[1-4])?", str(period)):
                message = (
                    f"الفترة المطلوبة {period}. "
                    if lang == "ar"
                    else f"Requested period {period}. "
                ) + message
        return {
            "action": action,
            "language": lang,
            "payload": json.dumps(params, ensure_ascii=False),
            "state": json.dumps(record, ensure_ascii=False),
            "query": q,
            "message": message,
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
        change = amendment(q, places(q))
        if change and change[0] == "cancel":
            previous.pop("pending", None)
            hint = (
                "حسنًا، لن أغيّر الفترة. كيف أقدر أساعدك؟"
                if lang == "ar"
                else "Okay, I’ll leave the period unchanged. What would you like to check?"
            )
            return {**result(), "action": "snapshot"}
        if change:
            if not previous:
                hint = (
                    "أي مؤشر أو موضوع تقصد؟"
                    if lang == "ar"
                    else "Which metric or policy should I apply that to?"
                )
                return result()
            action, p, lang, topic = revise(
                previous,
                change,
                lang,
                bool(re.fullmatch(r"(?:q[1-4]|[0-9]{4})[?؟]?", q)),
            )
            risk_requested = previous.get("pending", previous).get("risk", False)
            if topic:
                q = topic
            elif risk_requested:
                q += " risk"
            return result(action, p)
        if policy_intent(q):
            return result("rag")

        def unique(pairs):
            if len(dict(pairs)) != len(pairs):
                raise ValueError
            return dict(pairs)

        obj = json.loads(
            proposal.strip()
            .removeprefix("\x60\x60\x60json")
            .removesuffix("\x60\x60\x60"),
            object_pairs_hook=unique,
        )
        action = obj["action"]
        p = obj.get("params", {})
        if not isinstance(p, dict):
            return result()
        npl = bool(re.search(r"\bnpl\b|تعثر", q)) and bool(
            re.search(r"ratio|rate|نسب|معدل|تعثر التمويل", q)
        )
        if npl and not re.search(
            "definition|formula|calculated|كيف|تعريف|حدود|threshold|limit for", q
        ):
            if action != "compute_kpi" or p.get("metric") != "npl_ratio":
                p = {"metric": "npl_ratio", "filters": p.get("filters", {})}
                action = "compute_kpi"
            selected = [
                value for value, pattern in PRODUCTS.items() if re.search(pattern, q)
            ]
            if selected and isinstance(p.get("filters", {}), dict):
                p.pop("product", None)
                p.setdefault("filters", {})["product"] = selected
            elif p.get("product") or p.get("filters", {}).get("product"):
                return result()
        if re.search(
            r"(?:كم عدد|count|how many).*(?:الممدد|extended complaints|extensions)|payroll|رواتب",
            q,
        ):
            return result()
        if action == "rag":
            return result("rag")
        if action == "nonbank":
            hint = (
                "أختص بسياسات بنك سهيل ومؤشراته. ما الموضوع البنكي اللي يهمّك؟"
                if lang == "ar"
                else "I specialize in Suhail Bank’s policies and performance. Which banking topic can I help with?"
            )
            return result()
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
        if snapshot and len(set(re.findall(r"(?:19|20)\d\d", q))) > 1:
            return result()
        if snapshot and re.search(r"q[1-4]|الربع", q):
            p.pop("as_of", None)
            f.pop("as_of", None)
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
        elif isinstance(p.get("filters"), dict):
            p.pop("filters")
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
        if (
            mentioned
            and not selected
            and len(mentioned) == 1
            and not re.search("except|exclude|without|بدون|باستثناء|لا تشمل", q)
        ):
            f["region"] = list(mentioned.values())
            p["filters"] = f
            selected = mentioned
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
