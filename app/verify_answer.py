"""Check model-selected references and numbers against retrieved text."""

import json
import re
import unicodedata as ud


def main(context: str, draft: str, language: str) -> dict:
    fallback = {
        "answer": "لا تتوفر هذه المعلومة في مستندات بنك سهيل أو بياناته، ولا أقدّم أرقاما أو إجابات مخمّنة."
        if language == "ar"
        else "I cannot answer this from Suhail Bank's documents or data, and I don't guess or invent figures."
    }
    try:
        obj = json.loads(
            draft.strip().removeprefix("\x60\x60\x60json").removesuffix("\x60\x60\x60")
        )
        answer = obj["answer"].strip()
        # Passage positions mean nothing to the reader and their digits would
        # fail the number check, e.g. "حسب الجدول في الوثيقة رقم 2".
        answer = re.sub(
            r"\s*(?:\b(?:according to|as (?:stated|shown|mentioned) in|per|in|see)\s+)?"
            r"(?:(?:حسب|وفق[اًا]? ل|كما (?:هو )?(?:مذكور|ورد|موضح) في|في|انظر)\s+)?"
            r"(?:(?:ال)?جدول\s+(?:في\s+)?)?"
            r"(?:the\s+)?(?:ال)?(?:وثيق[ةه]|مقتطف|مصدر|نص|فقر[ةه]|passage|document|excerpt|source)\s*(?:رقم\s*|no\.?\s*|#)?\d+\b",
            "",
            answer,
            flags=re.IGNORECASE,
        ).strip()
        # "لا يوجد X، بل هو Y" denies the question and then answers it.
        # State it directly: "X هو Y".
        answer = re.sub(
            r"^لا (?:يوجد|توجد) ([^،.]+)،\s*بل (هو|هي)\s+", r"\1 \2 ", answer
        )
        refs = re.findall(r"^\[([^\]\n]+)\]", context, flags=re.MULTILINE)
        ids = obj["sources"]
        if (
            not answer
            or len(answer) > 1200
            or re.search(r"https?://|[<>\[\]]|\.pdf|\.docx", answer)
            or not ids
        ):
            return fallback
        if not isinstance(ids, list) or any(
            type(i) != int or i < 1 or i > len(refs) for i in ids
        ):
            return fallback
        # A model that finds nothing relevant still cites a passage. Return the
        # standard refusal instead of a citation that supports nothing.
        if re.search(
            r"(?:excerpts?|passages?|documents?|sources?|context)\s+(?:provided\s+)?"
            r"(?:do(?:es)?\s+not|don't|doesn't)\s+(?:contain|include|mention|provide|specify)"
            r"|no (?:relevant )?information (?:is |was )?(?:provided|available|given)"
            r"|لا (?:تتضمن|تحتوي|يوجد|توجد|تذكر) (?:المصادر|المقتطفات|النصوص|معلومات)",
            answer,
            re.IGNORECASE,
        ):
            return fallback
        if language == "en":
            # Drop Arabic letters glued to an English word, e.g. "الResolution".
            answer = re.sub(r"[ء-ي]+(?=[A-Za-z])", "", answer)
            answer = answer[:1].upper() + answer[1:]
            # Fee tables are bilingual; keep the currency in the answer's language.
            answer = re.sub(
                r"(\d[\d,]*(?:\.\d+)?)\s*(?:ريال(?:ا| سعودي)?|ر\.س)", r"SAR \1", answer
            )
        if language == "ar":
            answer = re.sub(r"\b(?:SAR|SR)\s*(\d[\d,]*(?:\.\d+)?)", r"\1 ريال", answer)
        if language == "ar" and not re.search("[ء-ي]", answer):
            return fallback
        if language == "en" and not re.search("[a-zA-Z]", answer):
            return fallback
        # In the minimum payment clause the excess is part of the debt.
        # Calling it a fee would conflict with the fee schedule.
        if language == "en" and any(
            "الشروط_والأحكام_البطاقات_الائتمانية.pdf §4 " in refs[i - 1] for i in ids
        ):
            answer = re.sub(
                r"\bover[ -](?:the[ -])?limit (?:charges?|fees?|amounts?)\b",
                "over-limit amounts",
                answer,
                flags=re.IGNORECASE,
            )
        # Prefer the reviewed translation if generation could turn a total
        # deadline into an incremental duration.
        if "سياسة_معالجة_الشكاوى_الإصدار_2.pdf §5.1 " in context and re.search(
            r"additional|extra|longer|plus|اضافي|إضافي", answer, re.IGNORECASE
        ):
            for i in ids:
                passage = re.split(r"(?m)^\[[^\]\n]+\]", context)[i]
                if language == "en" and "\nEnglish gloss. " in passage:
                    return {
                        "answer": passage.split("\nEnglish gloss. ")[1].strip()
                        + "\n"
                        + refs[i - 1]
                    }
            return fallback

        def numbers(text):
            s = (
                "".join(str(ud.decimal(c)) if c.isdecimal() else c for c in text)
                .replace("٫", ".")
                .replace("٪", "%")
            )
            return set(re.findall(r"\d+(?:[.,]\d+)*%?", s))

        passages = re.split(r"(?m)^\[[^\]\n]+\]", context)[1:]
        # A bare yes or no hides the rule. When the extension clause is cited,
        # add its own sentence on how extended complaints are counted.
        if re.fullmatch(r"(?:لا|نعم|no|yes)[.!،]?", answer, re.IGNORECASE):
            for i in ids:
                if "سياسة_معالجة_الشكاوى_الإصدار_2.pdf §5.1 " not in refs[i - 1]:
                    continue
                passage = passages[i - 1]
                if language == "en" and "\nEnglish gloss. " in passage:
                    rule = passage.split("\nEnglish gloss. ")[1].strip().split(". ")[-1]
                else:
                    found = re.search(r"تحتسب الشكوى الممددة[^.؛]*", passage)
                    rule = found[0] if found and language == "ar" else ""
                if rule:
                    sep = "، " if language == "ar" else ". "
                    answer = answer.rstrip(".!،") + sep + rule.rstrip(".") + "."
                    break
        if numbers(answer) - numbers(
            " ".join(re.sub(r"^ Passage \d+", "", passages[i - 1]) for i in ids)
        ):
            return fallback
        # Deadlines read better, and compare reliably, as digits: "ثلاثة أيام" -> "3 أيام".
        spelled = {
            "يومين": "2 يوم",
            "ثلاثة": "3",
            "ثلاث": "3",
            "أربعة": "4",
            "أربع": "4",
            "خمسة": "5",
            "خمس": "5",
            "ستة": "6",
            "سبعة": "7",
            "ثمانية": "8",
            "تسعة": "9",
            "عشرة": "10",
            "عشر": "10",
            "two": "2",
            "three": "3",
            "four": "4",
            "five": "5",
            "seven": "7",
            "ten": "10",
        }
        answer = re.sub(
            r"\b(يومين|ثلاثة|ثلاث|أربعة|أربع|خمسة|خمس|ستة|سبعة|ثمانية|تسعة|عشرة|عشر|two|three|four|five|seven|ten)"
            r"(?=\s+(?:أيام|يوم|(?:calendar |business |working )?days)\b)|\bيومين\b",
            lambda m: spelled[m[0].lower()],
            answer,
            flags=re.IGNORECASE,
        )
        return {
            "answer": answer
            + ("\n\n**المصادر:**" if language == "ar" else "\n\n**Sources:**")
            + "".join("\n- " + ref for ref in dict.fromkeys(refs[i - 1] for i in ids))
        }
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        return fallback
