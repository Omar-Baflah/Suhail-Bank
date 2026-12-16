"""Check model-selected references and numbers against retrieved text."""

import json
import re
import unicodedata as ud


def main(context: str, draft: str, language: str) -> dict:
    fallback = {
        "answer": "لا تتوفر معلومات كافية في المصادر."
        if language == "ar"
        else "Insufficient information in the available sources."
    }
    try:
        obj = json.loads(
            draft.strip().removeprefix("\x60\x60\x60json").removesuffix("\x60\x60\x60")
        )
        answer = obj["answer"].strip()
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
        # A valid duration in a second cited clause cannot authorize an
        # unrelated event. Bind review windows to the escalation clause.
        normalized = "".join(
            str(ud.decimal(c)) if c.isdecimal() else c for c in answer.casefold()
        )
        windows = re.findall(
            r"(\d+)\s*(?:calendar\s+|business\s+)?(?:days?\b|يوم|أيام)", normalized
        )
        if windows and re.search(
            r"complaint review|review within|request (?:a )?review|مراجعة الشكوى",
            normalized,
        ):
            review = " ".join(
                passages[i - 1] for i in ids if "§7 pp.2-3" in refs[i - 1]
            )
            bound = re.search(
                r"طلب مراجعة الشكوى.*?خلال (\d+) يوما من تاريخ الإغلاق", review
            )
            if (
                not bound
                or windows != [bound[1]]
                or re.search(
                    r"business days|أيام عمل|from opening|من تاريخ الفتح", normalized
                )
            ):
                return fallback
        if numbers(answer) - numbers(
            " ".join(re.sub(r"^ Passage \d+", "", passages[i - 1]) for i in ids)
        ):
            return fallback
        return {
            "answer": answer
            + "\n"
            + " · ".join(dict.fromkeys(refs[i - 1] for i in ids))
        }
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        return fallback
