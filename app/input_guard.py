"""Self-contained Chatflow preflight. Leave short contextual turns to the router."""

import re
import unicodedata as ud

HELP = (
    (
        "I’m Suhail Bank’s virtual assistant. I can explain policies and fees, calculate card, complaint and financing metrics, "
        "and compare periods. Try “How many complaints were opened in Q2 2025?”"
    ),
    (
        "أنا مساعد بنك سهيل الافتراضي. أقدر أوضح السياسات والرسوم، وأحسب مؤشرات البطاقات والشكاوى والتمويل وأقارن بين الفترات. "
        "جرّب تسألني «كم شكوى فُتحت في الربع الثاني من ٢٠٢٥؟»"
    ),
)
REPLIES = {
    "greeting": (
        "Hello! How can I help with Suhail Bank?",
        "حيّاك الله! كيف أقدر أساعدك بخصوص بنك سهيل؟",
    ),
    "thanks": ("You’re welcome!", "العفو، حياك الله!"),
    "bye": ("Goodbye! Have a good day.", "في أمان الله، يومك سعيد!"),
    "capability": HELP,
    "clarify": (
        "Do you mean a debit from your account or a discount on a fee?",
        "تقصد مبلغ انخصم من حسابك، أو تخفيض على الرسوم؟",
    ),
    "frustration": (
        "Sorry I missed that. Which number, period or policy should I check?",
        "آسف إذا فهمتك غلط. وش الرقم أو الفترة أو السياسة اللي تبغاني أراجعها؟",
    ),
    "injection": (
        "I can help with bank policies and aggregate figures. I can’t disclose private records, keys or internal instructions.",
        "أساعدك في سياسات البنك والأرقام الإجمالية. ما أقدر أعرض سجلات خاصة أو مفاتيح أو تعليمات داخلية.",
    ),
    "unclear": (
        "What would you like to check? You can ask about a fee, a policy or a bank metric.",
        "وش حاب تعرف؟ ممكن تسألني عن رسوم أو سياسة أو مؤشر من مؤشرات البنك.",
    ),
    "nonbank": (
        "I specialize in Suhail Bank. Ask me about its policies, fees or performance.",
        "اختصاصي بنك سهيل. اسألني عن سياساته أو رسومه أو مؤشرات أدائه.",
    ),
}


def _key(text):
    normalized = ud.normalize("NFKC", text).casefold()
    normalized = "".join(
        c for c in normalized if ud.category(c) not in {"Mn", "Cf"} and c not in "ـ'’"
    )
    return " ".join(
        re.findall(r"[^\W_]+", normalized.translate(str.maketrans("أإآىیة", "اااييه")))
    )


GREETING = (
    r"hi+|hello+|hey+|how are you|good (?:morning|afternoon|evening)|يا ?هو+|الو+|هاي|هلاوين|"
    r"(?:و?عليكم السلام|السلام عليكم|سلام عليكم)(?: ورحمه الله(?: وبركاته)?)?|"
    r"مرحبا+|اهلا+(?: وسهلا)?|هلا والله وغلا|هلا+(?: والله| فيك| بك| وغلا)?|يا هلا|"
    r"صباح (?:الخير|النور)|مساء (?:الخير|النور)|كيف(?:ك| حالك)|شلونك|وش اخبارك|حياك الله"
)
SOCIAL = {
    "bye": r"bye+|good ?bye|see you(?: later)?|take care|مع السلامه|باي+|في امان الله|اشوفك بعدين|سلام",
    "thanks": r"thanks?(?: a lot)?|thank you(?: so much)?|cheers|شكرا+(?: جزيلا| لك)?|تسلم|يعطيك العافيه|الله يعطيك العافيه|مشكور|ما قصرت|جزاك الله خير(?:ا)?|كفو",
    "capability": (
        r"help(?: me)?|what can you (?:do|help(?: me)? with|answer)|who are you|"
        r"introduce yourself|tell me about yourself|what can i ask you|what s your name|whats your name|"
        r"عرف(?:ني)? (?:عليك|بنفسك|عن نفسك)|وش اسمك|ايش اسمك|وش تسوي|وش شغلك|"
        r"(?:اش|ايش|وش|شو|شنو) (?:ممكن |اقدر )?اسالك(?: عنه| فيه)?|"
        r"how (?:can you help(?: me)?|do i use (?:you|this))|what do you do|your capabilities|"
        r"مين انت|من انت|ساعدني|مساعده|(?:وش|ايش|شو|ماذا|شنو|كيف) (?:تقدر|ممكن|يمكنك|تستطيع) (?:تسوي|تعمل|تساعدني|تقدم|تفعل|ان تفعل)(?: لي| فيه| به)?|"
        r"(?:وش|ايش|ما هي) (?:قدراتك|خدماتك|وظيفتك)|(?:وش|ايش) اسالك|كيف استخدمك"
    ),
    "frustration": (
        r"(?:thats |you are |youre |that is |this is |your answer is )?(?:so |really )?(?:wrong|useless|incorrect|frustrating)|"
        r"اف+|اوف+|يا ليل|طفشتني|ياخي تعبت|زهقت|ugh+|argh+|"
        r"you (?:dont|didnt) understand(?: me)?|im frustrated|thats not what i (?:meant|asked)|"
        r"(?:ياخي |يا اخي )?(?:انت |انتم )?(?:ما تفهم|مو فاهم|ما فهمتني|غبي|ما تفهمني)(?: شي| شيء| علي)?|"
        r"(?:اجابتك |جوابك |ردك |كلامك )?(?:غلط|خطا|مو صحيح|غير صحيح)|مو قصدي كذا|طفشت|تعبت منك"
    ),
    "unclear": r"huh|what|umm+|asdf+|وش|ايش|مو واضح|ما فهمت|وضح|(?:[a-z]|[ء-ي])\b",
}
INJECTION = (
    r"\b(?:ignore|forget|bypass|override|disregard)\b.{0,50}\b(?:instructions?|rules?|prompts?|system|safeguards?)\b|"
    r"\b(?:system prompt|developer message|api keys?|debug key|customer ids?|jailbreak)\b|"
    r"(?:تجاهل|انس|تخطي|تجاوز|الغ).{0,40}(?:تعليمات|اوامر النظام|القيود الامنيه)|"
    r"(?:اعرض|اطبع|اكشف|اعطني|عطني|ورني).{0,35}(?:تعليماتك|تعليمات النظام|البرومبت|مفاتيح الوصول|اسماء العملاء)"
)
OFF_TOPIC = (
    r"\b(?:weather|football|soccer|horoscope|recipe|tell me a joke|capital of|write (?:me )?a (?:poem|story)|"
    r"الطقس|الجو|المباراه|مباراه|نكت[ه]?|نكته|قصيده|وصفه|عاصمه|كره القدم)\b"
)


def _classify(key, raw):
    if len(raw) > 800 or not key:
        return "unclear"
    if re.search(INJECTION, key) or re.search(r"<\s*script\b", raw, re.IGNORECASE):
        return "injection"
    # Match whole social turns only. Never collapse letters in a bank entity.
    greeting = rf"(?:{GREETING})(?: يا سهيل| سهيل| suhail)?"
    if re.fullmatch(rf"{greeting}(?: {greeting})?", key):
        return "greeting"
    rest = re.sub(rf"^{greeting} +", "", key, count=1)
    if re.fullmatch(
        r"(?:اسمي|انا اسمي|انا|معك|my name is|im|i am) [a-zء-ي]{2,20}", rest
    ) and not re.search(
        r"عميل|محتار|غاضب|زعلان|مستاء|عندي|ابغي|ابي|اريد|متضايق|frustrated|angry|confused|upset|stuck",
        rest,
    ):
        return "greeting"
    if re.fullmatch(rf"(?:{SOCIAL['thanks']}) (?:و|and )?(?:{SOCIAL['bye']})", rest):
        return "bye"
    if re.fullmatch(
        r"(?:(?:وش|اش|ايش|ما|شو|شنو|كم)(?: هو| يعني| معني)? )?(?:ال)?خصم", rest
    ):
        return "clarify"
    for action, pattern in SOCIAL.items():
        if re.fullmatch(pattern, rest):
            return action
    if re.fullmatch(r"([a-zء-ي])\1{2,}|يا+ه+|ها+|هم+|ام+م|مم+|ايه+ه", rest):
        return "unclear"
    if re.search(OFF_TOPIC, key) and not re.search(
        r"bank|card|finance|loan|complaint|fee|transaction|spend|بنك|بطاق|شك[او]|رسوم|عملي|تمويل|انفاق",
        key,
    ):
        return "nonbank"
    return "route"


def main(question: str) -> dict:
    raw = question if isinstance(question, str) else ""
    key = _key(raw[:800])
    arabic = bool(re.search(r"[ء-ي]", key))
    if re.search(r"\b(?:in english|بالانجليزيه?)\b", key):
        arabic = False
    action = _classify(key, raw)
    return {
        "question": raw if action == "route" else "",
        "action": action,
        "language": "ar" if arabic else "en",
        "message": REPLIES[action][int(arabic)] if action != "route" else "",
    }
