"""Offline BM25 retrieval. Glossary entries add synonyms only on the search copy."""

import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache

GLOSSARY = """
lost stolen theft فقدان سرقتها سرقة
payment payments سداد للسداد
minimum ادني
monthly شهري
statement كشف الكشف
dispute disputes chargebacks اعتراض
grace سماح
cash نقدي
cancel cancellation الغاء
liability يتحمل
law قانون
profit ربح
fraud احتيال
credit ائتمانية ائتماني
card cards بطاقة بطاقات
complaints complaint شكوي شكاوي
extended extension extensions تمديد ممددة
escalation escalate escalated تصعيد
review reviews مراجعة
retention retain حفظ
records سجلات
channels قنوات
resolution معالجة
days deadline مدة مدد
compliance التزام
maximum اقصي
limit limits حد حدود
warning انذار
early مبكر
risk مخاطر
threshold thresholds عتبة
balance رصيد
annual سنوية
fee fees رسوم
international دولية دولي
reporting تقارير
conversion fx rates تحويل صرف
usd dollar دولار
eur euro يورو
gbp جنيه
aed درهم
spend انفاق
npl تعثر
mortgage عقاري
personal شخصي
auto سيارات
financing تمويل
"""
SYNONYMS = {
    word: group.split()[0] for group in GLOSSARY.splitlines() for word in group.split()
}
STOP = {
    "the",
    "a",
    "an",
    "on",
    "of",
    "how",
    "what",
    "are",
    "is",
    "with",
    "if",
    "and",
    "or",
    "to",
    "for",
    "do",
    "does",
    "can",
    "i",
    "my",
    "must",
    "in",
    "be",
    "by",
    "from",
    "was",
    "في",
    "او",
    "ما",
    "و",
    "علي",
    "من",
    "عن",
    "هل",
    "متي",
    "كم",
    "هذا",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text.casefold())
    return "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c
        for c in text
        if unicodedata.category(c) not in {"Mn", "Cf"} and c != "ـ"
    ).translate(str.maketrans("أإآىی٫٪", "ااايي.%"))


def terms(text: str, expand: bool = True) -> Counter:
    tokens = []
    for word in re.findall(r"\d+(?:[.,-]\d+)*%?|[^\W\d_]+", normalize(text)):
        if word in STOP:
            continue
        tokens.append(word)
        if expand:
            stem = word.removeprefix("ال")
            if stem in SYNONYMS:
                tokens.append("~" + SYNONYMS[stem])
    return Counter(tokens)


document_terms = lru_cache(512)(terms)


def scores(question: str, chunks: list[dict], expand: bool = True) -> list[float]:
    documents = [document_terms(c["text"], expand) for c in chunks]
    query = terms(question, expand)
    count = len(documents)
    avg = sum(d.total() for d in documents) / max(count, 1)
    df = Counter(t for d in documents for t in d)
    idf = {t: math.log((count + 1) / (df[t] + 0.5)) for t in query}
    result = []
    for doc in documents:
        scale = 1.2 * (0.25 + 0.75 * doc.total() / (avg or 1))
        result.append(sum(idf[t] * doc[t] * 2.2 / (doc[t] + scale) for t in query))
    return result


def rank(question: str, chunks: list[dict]) -> list[dict]:
    # Do not retain user queries in a process-wide cache.
    pairs = zip(scores(question, chunks), chunks)
    return [row for score, row in sorted(pairs, key=lambda pair: -pair[0]) if score > 0]
