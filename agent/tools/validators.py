"""Strict input normalization and validation for spoken order IDs, digits, and confirmations."""

from __future__ import annotations

import re

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_DEVANAGARI_WORDS: dict[str, str] = {
    "शून्य": "zero",
    "जीरो": "zero",
    "एक": "one",
    "दो": "two",
    "तीन": "three",
    "चार": "four",
    "पांच": "five",
    "पाँच": "five",
    "छह": "six",
    "छे": "six",
    "सात": "seven",
    "आठ": "eight",
    "नौ": "nine",
    "सौ": "sau",
}

_DIGIT_WORDS: dict[str, str] = {
    "zero": "0",
    "oh": "0",
    "o": "0",
    "shunya": "0",
    "sunya": "0",
    "one": "1",
    "ek": "1",
    "two": "2",
    "do": "2",
    "three": "3",
    "teen": "3",
    "four": "4",
    "char": "4",
    "chaar": "4",
    "five": "5",
    "paanch": "5",
    "panch": "5",
    "six": "6",
    "chhe": "6",
    "che": "6",
    "seven": "7",
    "saat": "7",
    "sat": "7",
    "eight": "8",
    "aath": "8",
    "ath": "8",
    "nine": "9",
    "nau": "9",
}

_HUNDRED_WORDS = {"hundred", "sau", "so"}

_YES_PATTERNS = (
    r"\byes\b",
    r"\byeah\b",
    r"\byep\b",
    r"\byup\b",
    r"\bsure\b",
    r"\bconfirm\b",
    r"\bconfirmed\b",
    r"\bgo ahead\b",
    r"\bproceed\b",
    r"\bcancel it\b",
    r"\bplease cancel\b",
    r"\bhaan\b",
    r"\bhanji\b",
    r"\bhaan ji\b",
    r"\bha\b",
    r"\bkar do\b",
    r"\bkardo\b",
    r"\bkar dijiye\b",
    r"\bbilkul\b",
    r"\btheek hai\b",
    r"\bthik hai\b",
    r"हाँ",
    r"हां",
    r"जी",
    r"कर दो",
    r"कर दीजिए",
)

_NO_OR_UNCERTAIN_PATTERNS = (
    r"\bno\b",
    r"\bnope\b",
    r"\bnah\b",
    r"\bnahi\b",
    r"\bnahin\b",
    r"\bmat\b",
    r"\bdon'?t\b",
    r"\bdo not\b",
    r"\bcancel mat\b",
    r"\bmaybe\b",
    r"\bperhaps\b",
    r"\bnot sure\b",
    r"\bwait\b",
    r"\bhold on\b",
    r"\bruko\b",
    r"\bshayad\b",
    r"\bsoch\b",
    r"\bchange my mind\b",
    r"नहीं",
    r"नही",
    r"मत",
    r"शायद",
    r"रुको",
)


def _replace_devanagari_words(text: str) -> str:
    out = text.translate(_DEVANAGARI_DIGITS)
    for hi, en in _DEVANAGARI_WORDS.items():
        out = out.replace(hi, f" {en} ")
    return out


def _spoken_tokens_to_digits(text: str) -> str:
    """Convert spoken English/Hindi number tokens (including 'ek sau teen', 'double one') to digits."""
    cleaned = _replace_devanagari_words(text).lower()
    cleaned = re.sub(r"\b(?:o\s+r\s+d|ord)\b", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s-]", " ", cleaned).replace("-", " ")
    tokens = cleaned.split()

    for i, tok in enumerate(tokens):
        if tok in _HUNDRED_WORDS and i > 0:
            hundreds_digit = _DIGIT_WORDS.get(tokens[i - 1]) or (
                tokens[i - 1] if tokens[i - 1].isdigit() else None
            )
            if hundreds_digit and len(hundreds_digit) == 1:
                tail_digits: list[str] = []
                for rt in tokens[i + 1 : i + 4]:
                    if rt.isdigit():
                        tail_digits.append(rt)
                    elif rt in _DIGIT_WORDS:
                        tail_digits.append(_DIGIT_WORDS[rt])
                    elif rt == "and":
                        continue
                    else:
                        break
                if tail_digits:
                    tail_num = int("".join(tail_digits))
                    if tail_num < 100:
                        return f"{int(hundreds_digit) * 100 + tail_num}"

    out: list[str] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in ("double", "triple") and idx + 1 < len(tokens):
            nxt = tokens[idx + 1]
            nxt_digit = nxt if (nxt.isdigit() and len(nxt) == 1) else _DIGIT_WORDS.get(nxt)
            if nxt_digit:
                repeat = 2 if tok == "double" else 3
                out.append(nxt_digit * repeat)
                idx += 2
                continue
        if tok.isdigit():
            out.append(tok)
        elif tok in _DIGIT_WORDS:
            out.append(_DIGIT_WORDS[tok])
        idx += 1
    return "".join(out)


def normalize_order_id(raw: str | None) -> str | None:
    """Normalize inputs like 'ORD-103', 'O R D one zero three', 'ek sau teen' -> 'ORD-103'."""
    if not raw or not isinstance(raw, str):
        return None
    text = _replace_devanagari_words(raw).strip()
    if not text:
        return None

    direct = re.search(r"(?:ord[\s\-_]*)?(\d{3})\b", text, re.IGNORECASE)
    if direct:
        return f"ORD-{direct.group(1)}"

    spoken = _spoken_tokens_to_digits(text)
    if re.fullmatch(r"\d{3}", spoken):
        return f"ORD-{spoken}"
    return None


def normalize_phone_last4(raw: str | None) -> str | None:
    """Normalize spoken or typed 4-digit phone suffix; return None if not exactly 4 digits."""
    if not raw or not isinstance(raw, str):
        return None
    text = _replace_devanagari_words(raw).strip()
    digits_only = re.sub(r"\D", "", text)
    if len(digits_only) == 4:
        return digits_only

    spoken = _spoken_tokens_to_digits(text)
    if len(spoken) == 4 and spoken.isdigit():
        return spoken
    return None


def is_clear_yes(utterance: str | None) -> bool:
    """Return True only for an unambiguous affirmative with no negation or hesitation."""
    if not utterance or not isinstance(utterance, str):
        return False
    lowered = utterance.strip().lower()
    if not lowered:
        return False

    for pat in _NO_OR_UNCERTAIN_PATTERNS:
        if re.search(pat, lowered):
            return False

    return any(re.search(pat, lowered) for pat in _YES_PATTERNS)


def is_clear_no_or_uncertain(utterance: str | None) -> bool:
    """Return True when the caller says no, maybe, wait, or similar."""
    if not utterance or not isinstance(utterance, str):
        return False
    lowered = utterance.strip().lower()
    return any(re.search(pat, lowered) for pat in _NO_OR_UNCERTAIN_PATTERNS)
