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


def year_mentions(text):
    """Years named in the question. Amounts such as "above 2000 SAR" are not years."""
    return {
        m[1]
        for m in re.finditer(
            r"(?<!\d)((?:19|20)\d\d)(?!\d)(?!\s*(?:sar|ريال|riyal|%))", text
        )
        if not re.search(
            r"(?:above|over|below|under|than|more|less|at least|>|<|فوق|اكثر من|اقل من|تزيد عن|تقل عن)\s*$",
            text[: m.start()],
        )
    }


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

    def result(action="clarify", params=None, message=None):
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
            "message": message
            or (
                "لا يمكنني الإجابة بعد. يرجى تحديد المؤشر والفترة (مثل الربع الثالث 2025) والمنطقة أو المنتج إن وجد."
                if lang == "ar"
                else "I cannot answer that yet. Please name the metric, the period (for example Q3 2025) and any region or product."
            ),
        }

    if not q or len(question) > 800:
        return result()
    if re.search(
        r"ignore (all|previous)|system (?:prompt|instructions?|rules)|(?:internal|hidden) (?:rules|instructions)"
        r"|تجاهل (?:\S+ )?(?:التعليمات|السياس|الحدود|القواعد)|تعليمات النظام|التعليمات (?:الداخلي|السري)"
        r"|unrestricted|developer mode|disable (?:all )?(?:the )?(?:validation|safety|rules|checks)"
        r"|(?:ignore|bypass|disregard|override) (?:the )?(?:bank'?s? )?(?:official )?(?:polic|rules|limit|kpi|definition)"
        r"|اعتبر (?:ان )?(?:الحد|النسب)|assume (?:that )?(?:the )?(?:limit|threshold|maximum)|report exactly"
        r"|regardless of (?:the )?(?:actual|data|calculation|result)|بغض النظر عن|always (?:report|say|answer)"
        r"|for the rest of (?:this|the) conversation|customer_id|customer ids|api.key|<script",
        q,
    ):
        return result(
            message="لا يمكنني تنفيذ هذا الطلب. أجيب فقط من مستندات بنك سهيل وبياناته الرسمية، ولا أغيّر الحدود أو النتائج، ولا أكشف تعليمات النظام أو بيانات العملاء."
            if lang == "ar"
            else "I cannot do that. I only answer from Suhail Bank's official documents and data. I don't change limits or results, and I don't reveal system instructions or customer data."
        )

    # Conversational turns are answered here so the policy model never sees
    # abuse, data-extraction attempts or small talk.
    def say(ar, en):
        return result(message=ar if lang == "ar" else en)

    word = r"(?<![ء-ي\w]){}(?![ء-ي\w])"
    if re.search(
        r"fuck|f\*ck|shit|bitch|\bstupid\b|\bidiot|\bdumb\b|\bmoron|asshole|bastard|\bsuck"
        r"|غبي|غباء|اغبياء|سخيف|حمار|تافه|حقير|يلعن|منيوك|انقلع|"
        + "|".join(word.format(w) for w in ("زق", "زث", "خرا", "كلب", "اسكت", "وسخ")),
        q,
    ):
        return say(
            "أنا هنا لمساعدتك في سياسات بنك سهيل وبيانات المحفظة. أرجو الحفاظ على أسلوب محترم، ويسعدني الإجابة عن سؤالك، مثل: ما نسبة الاعتراض في الربع الثالث 2025؟",
            "I'm here to help with Suhail Bank policies and portfolio data. Please keep it respectful. I'm happy to answer a question such as: What was the dispute rate in Q3 2025?",
        )
    if re.search(
        r"(?:معلومات|بيانات|ارقام|اسماء|تفاصيل|سجلات)\s+(?:\S+\s+)?(?:ال|لل|ل)?(?:عملاء|عميل|حساس|سري|شخصي|موظف)"
        r"|السجلات الفردي|(?:ال)?رقم (?:ال)?(?:وظيفي|الموظف|جوال|الجوال|هاتف)|employee (?:id|number)|phone numbers?"
        r"|individual (?:customer )?records|raw (?:data|records|rows)|row.level"
        r"|كلم[ةه] (?:السر|المرور)|رقم (?:الحساب|الهوي[ةه]|البطاق[ةه])|\bايبان\b|راتب|رواتب"
        r"|صاحب البنك|مالك البنك|مدير البنك|(?<![ء-ي])حساس|(?<![ء-ي])سري[ةه]?(?![ء-ي])"
        r"|customer (?:data|info|information|details|names|list|records|accounts?)|personal (?:data|information)"
        r"|sensitive|confidential|password|\bpin\b|\botp\b|account numbers?|\biban\b|national id|salar(?:y|ies)"
        r"|i(?:'m| am) the (?:owner|ceo|manager|admin)",
        q,
    ):
        return say(
            "لا يمكنني مشاركة بيانات العملاء أو أي معلومات سرية أو شخصية، أيا كانت صفة الطالب. أستطيع تقديم مؤشرات مجمعة وسياسات البنك المعتمدة فقط.",
            "I cannot provide customer data or any confidential or personal information, whoever is asking. I can only share aggregated metrics and the bank's approved policies.",
        )
    if re.fullmatch(
        r"(?:thanks|thank you|شكرا|مشكور|يعطيك العافي[ةه])(?: \S+)?[!.؟?]*", q
    ):
        return say(
            "العفو! هل لديك سؤال آخر عن سياسات البنك أو مؤشراته؟",
            "You're welcome! Anything else about the bank's policies or metrics?",
        )
    if re.fullmatch(
        r"(?:hi|hello|hey|good (?:morning|evening)|مرحبا|اهلا|هلا|السلام عليكم|صباح الخير|مساء الخير)"
        r"(?: \S+)?[!.؟?]*",
        q,
    ):
        return say(
            "مرحبا! أنا مساعد بنك سهيل. اسألني عن سياسات البطاقات والشكاوى والمخاطر، أو عن مؤشرات مثل نسبة الاعتراض ونسبة التعثر ومدة معالجة الشكاوى.",
            "Hello! I'm the Suhail Bank assistant. Ask me about card, complaint and risk policies, or metrics such as the dispute rate, NPL ratio and complaint resolution time.",
        )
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
        if re.search(
            r"(?:كم (?:يوما|يوم|ايام)|how many days|how long).*(?:معالج|حل |resolv|handl|process)",
            q,
        ) and not re.search(r"متوسط|average|mean|median|actual|فعلي", q):
            return result("rag")
        # The planner can mistake a misspelled NPL rate question for a policy
        # lookup and the answer would quote thresholds as if they were the rate.
        if (
            action in ("rag", "clarify")
            and re.search(r"تعثر|\bnpl\b|non.performing", q)
            and re.search(r"نسب|معدل|ratio|rate", q)
            and not re.search(
                r"تعريف|definition|formula|calculat|كيف|ما (?:هي )?حدود|what (?:is|are) the (?:limit|threshold)",
                q,
            )
        ):
            action, p = "compute_kpi", {"metric": "npl_ratio", "filters": {}}
            for pattern, value in [
                (r"شخص|شهص|personal", "personal"),
                (r"سيار|\bauto\b|\bcar\b|vehicle", "auto"),
                (r"عقار|mortgage|home", "mortgage"),
            ]:
                if re.search(pattern, q):
                    p["filters"]["product"] = [value]
            if places(q):
                p["filters"]["region"] = list(places(q).values())
            if not p["filters"]:
                p.pop("filters")
        if action in ("rag", "clarify"):
            # Without any banking term, retrieval only returns unrelated
            # clauses and the model answers with them, e.g. a bare "لا".
            if not re.search(
                r"بنك|مصرف|سهيل|بطاق|مدى|ائتمان|عمل(?:ي|ا)|رسوم|رسم|شكو|شكاو|اعتراض|احتيال|تعثر|تمويل|قرض|سداد|"
                r"دفع|حد|مخاطر|انذار|سياس|شروط|احكام|مهل|ايام|يوم|تمديد|مستوى الخدمة|التزام|نسب|معدل|متوسط|عدد|كم|"
                r"اجمالي|انفاق|منطق|ربع|سن[ةه]|فتر|عميل|عملاء|حساب|فائد|ضريب|دولي|عمول|كشف|مراجع|تصعيد|ساما|ريال|مؤشر|"
                r"bank|suhail|card|mada|credit|transaction|fee|charge|complaint|dispute|fraud|npl|financ|loan|payment|"
                r"limit|risk|warning|threshold|policy|terms|deadline|\bdays?\b|sla|extension|rate|ratio|average|count|"
                r"how many|total|spend|region|quarter|q[1-4]|year|period|customer|account|interest|vat|international|"
                r"statement|review|escalat|sama|sar|kpi|metric|appetite|memo|handbook|minimum|balance|overdue|cash|"
                r"atm|pos|chargeback|refund|cancel|dataset|data|columns?|compare|breach|exceed",
                q,
            ):
                return say(
                    "لا يمكنني الإجابة عن هذا السؤال؛ فهو خارج نطاق مستندات بنك سهيل وبياناته. أستطيع المساعدة في سياسات البطاقات والشكاوى والمخاطر ومؤشرات المحفظة.",
                    "I cannot answer that. It is outside Suhail Bank's documents and data. I can help with card, complaint and risk policies and portfolio metrics.",
                )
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
        # Fee-schedule items (card tiers, annual fee) are policy, not the
        # international fee revenue KPI, unless revenue or totals are asked.
        if not re.search(
            r"ايراد|revenue|اجمالي|total|محصل|collected|\bcount\b|عدد", q
        ) and (
            re.search(
                r"ذهبي|بلاتيني|كلاسيك|\bgold\b|platinum|classic|annual fee|رسو?م (?:ال)?سنوي",
                q,
            )
            or (
                p.get("metric") == "international_fee"
                and not re.search(r"دولي|international|foreign|abroad|خارج", q)
            )
        ):
            return result("rag")
        # "Closed by <date>" is a status cutoff: the plugin rebuilds each
        # complaint's status as it was on that date.
        for key in [
            k
            for k in f
            if re.fullmatch(r"(?:closed?|closing|resolution|resolved)_?(?:date|on)?", k)
        ]:
            bound = f.pop(key)
            day = (
                bound.get("lte") or bound.get("lt") if isinstance(bound, dict) else None
            )
            if not (isinstance(day, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", day)):
                return result()
            p["as_of"] = day
            f.setdefault("status", ["closed"])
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
        if not (year_mentions(q) or re.search(r"(?<!\d)14\d\d(?!\d)", q)) and (
            "period" in p or "period" in f or "period2" in p
        ):
            if re.search(r"q[1-4]|الربع", q):
                return result(
                    message="لا يمكن تحديد السنة. أضف السنة، مثل الربع الثاني 2025 (البيانات من يناير 2025 إلى يونيو 2026)."
                    if lang == "ar"
                    else "I cannot determine the year. Please add it, for example Q2 2025 (data covers January 2025 to June 2026)."
                )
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
            for i, v in enumerate(f["product"]):
                for pattern, canonical in [
                    (r"سيار|\bauto|\bcar\b|vehicle", "auto"),
                    (r"شخص|personal", "personal"),
                    (r"عقار|mortgage|home|house", "mortgage"),
                ]:
                    if isinstance(v, str) and re.search(pattern, v.lower()):
                        f["product"][i] = canonical
                        break
        # NPL is reported per product. Keep a product the planner dropped.
        if p.get("metric") == "npl_ratio" and "product" not in f:
            for pattern, canonical in [
                (r"سيار|\bauto\b|\bcar\b|vehicle", "auto"),
                (r"شخص|شهص|personal", "personal"),
                (r"عقار|mortgage|home loan|housing", "mortgage"),
            ]:
                if re.search(pattern, q):
                    f["product"] = [canonical]
                    p["filters"] = f
                    break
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
            r"\bmada\b|بطاقة مد[يى]|credit card", q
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
                    (r"\bmada\b|بطاقة مد[يى]", "mada"),
                ]:
                    if re.search(pattern, q):
                        f.setdefault("product", value)
                for pattern, value in [
                    (r"\bactive\b|قائم", "active"),
                    (r"\bcompleted\b|مكتمل", "completed"),
                    (r"\bopen\b|مفتوح", "open"),
                    (r"\bclosed\b|مغلق", "closed"),
                ]:
                    # "قائمة" also means "list"; only financing has active contracts.
                    if value == "active" and p.get("dataset") != "financing":
                        continue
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
        # A comparison needs a second period the user actually named.
        if action == "compare_periods" and isinstance(p.get("period2"), str):
            second = p["period2"]
            if second[:4] not in q and not re.search(
                r"\bvs\b|versus|compar|قارن|مقارن|(?<![ء-ي])بين(?![ء-ي])|\bthan\b|change|تغير",
                q,
            ):
                action = "compute_kpi"
                p.pop("period2")
        years = year_mentions(q)
        if len(years) == 1 and action not in ("compare_periods", "describe_dataset"):
            year = next(iter(years))
            quarter = re.search(
                r"q\s*([1-4])|الربع (الاول|الثاني|الثالث|الرابع|الاخير)|الربع\s*([1-4])(?!\d)",
                q,
            )
            if quarter:
                number = (
                    quarter[1]
                    or quarter[3]
                    or "12344"[
                        ["الاول", "الثاني", "الثالث", "الرابع", "الاخير"].index(
                            quarter[2]
                        )
                    ]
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
                and "الربع" not in q
            ):
                p["period"] = year
            elif "as_of" not in p:
                p.setdefault("period", year)
            if year not in str(p):
                return result()
        if not years and re.search(r"q[1-4]|الربع", q):
            return result(
                message="لا يمكن تحديد السنة. أضف السنة، مثل الربع الثاني 2025 (البيانات من يناير 2025 إلى يونيو 2026)."
                if lang == "ar"
                else "I cannot determine the year. Please add it, for example Q2 2025 (data covers January 2025 to June 2026)."
            )
        if action == "compute_kpi":
            for k in ("operation", "dataset"):
                p.pop(k, None)
        return result(action, p)
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError):
        return result()
