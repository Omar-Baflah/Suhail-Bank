"""Search keys never replace the source text or change numeric punctuation."""

import difflib
import re
import unicodedata as ud

from .errors import Invalid, require

TRANSLATE = str.maketrans("أإآٱىی ک٫٪", "اااايي ك.%", "ـ")


def normalize(value: str) -> str:
    text = ud.normalize("NFKC", value).casefold().translate(TRANSLATE)
    return " ".join(
        "".join(
            str(ud.decimal(c)) if c.isdecimal() else c
            for c in text
            if ud.category(c) not in {"Cf", "Mn"}
        ).split()
    )


ALIASES = {
    "region": {
        "الرياض": "riyadh|الریاض",
        "المنطقة الشرقية": "eastern province|eastern region|الشرقية|الشرقيه|المنطقه الشرقيه|المنطقة الشرقيه|المنطقه الشرقية",
        "مكة المكرمة": "makkah|mecca|مكة|مكه|مكه المكرمه|مكة المكرمه",
        "المدينة المنورة": "madinah|medina|المدينه المنوره|المدينة|المدينه",
        "القصيم": "qassim|al qassim|qaseem|قصيم",
        "عسير": "aseer|asir",
        "تبوك": "tabuk|tabouk",
    },
    "product": {
        "بطاقة ائتمانية": "credit|credit card|credit cards|بطاقه ائتمانيه|البطاقات الائتمانية|البطاقة الائتمانية|ائتمانية",
        "بطاقة مدى": "mada|debit card|mada debit card|مدى",
        "بطاقة مسبقة الدفع": "prepaid|prepaid card|مسبقة الدفع",
        "تمويل شخصي": "personal|personal finance|personal financing|التمويل الشخصي|شخصي",
        "تمويل عقاري": "mortgage|mortgage finance|mortgage financing|التمويل العقاري|عقاري",
        "تمويل سيارات": "auto|auto finance|auto financing|car finance|سيارات",
        "حساب جاري": "current account|الحساب الجاري",
    },
    "channel": {
        "نقاط البيع": "pos|point of sale",
        "التجارة الإلكترونية": "e-commerce|ecommerce|online",
        "صراف آلي": "atm|الصراف الآلي",
        "التطبيق": "app|mobile app",
        "مركز الاتصال": "call center|call centre",
        "الفرع": "branch",
        "محالة من ساما": "sama|sama referral|ساما",
    },
    "category": {
        "رسوم": "fees|fee|الرسوم",
        "احتيال أو عملية غير مصرح بها": "fraud|unauthorized transaction|unauthorised transaction|احتيال|الاحتيال|عملية غير مصرح بها",
        "اعتراض على عملية": "dispute|transaction dispute|اعتراض",
        "تأخر التحويل": "transfer delay|delayed transfer",
        "خدمة العملاء": "customer service",
        "التمويل": "financing|finance|تمويل",
    },
    "merchant_category": {
        "إلكترونيات": "electronics",
        "سفر": "travel",
        "مطاعم": "restaurants|restaurant",
        "بقالة": "groceries|grocery",
        "وقود": "fuel",
        "أزياء": "fashion",
        "سحب نقدي": "cash withdrawal",
    },
    "transactions.status": {
        "COMPLETED": "مكتملة",
        "DECLINED": "مرفوضة",
        "REVERSED": "معكوسة",
    },
    "complaints.status": {"مغلقة": "closed|مغلقه", "مفتوحة": "open|مفتوحه"},
    "financing.status": {"قائم": "active", "مغلق": "closed"},
    "currency": {k: "" for k in ("SAR", "USD", "EUR", "AED", "GBP")},
}
LOOKUP = {
    field: {
        normalize(a): canonical
        for canonical, names in aliases.items()
        for a in [canonical, *names.split("|")]
        if a
    }
    for field, aliases in ALIASES.items()
}


def resolve(field: str, raw: str) -> str:
    require(isinstance(raw, str) and 0 < len(raw) <= 100)
    key = normalize(raw)
    lookup = LOOKUP[field]
    if field == "region":
        if key in {
            "المنطقة الغربية",
            "الغربية",
            "western region",
            "western province",
            "الشمال",
            "الجنوب",
        }:
            raise Invalid(
                "AMBIGUOUS_ENTITY",
                "Specify administrative regions.",
                list(ALIASES[field]),
            )
        # Only accept a prefixed form if the entire remainder is a known region.
        key = re.sub(r"^(?:و?[بل]?)?(?:منطقة )?", "", key)
    if key not in lookup:
        code = "UNKNOWN_REGION" if field == "region" else "INVALID_FILTER"
        suggestions = list(
            dict.fromkeys(
                lookup[k] for k in difflib.get_close_matches(key, lookup, 3, 0.62)
            )
        )
        raise Invalid(
            code,
            "Use a listed value or clarify the requested entity.",
            suggestions or list(ALIASES[field]),
        )
    return lookup[key]
