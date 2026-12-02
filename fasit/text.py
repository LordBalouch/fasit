"""Making text comparable, and building the patterns the answer keys are made of.

Everything is matched on `normalize`d text: lower case, one kind of quote mark, one kind of
space and dash. Patterns accept the ways a person (or a model) would reasonably write the
same value: "6 måneder" or "seks måneder", "12 500,00 kr" or "12500", "15.03.2026" or
"15. mars 2026". Small models sometimes answer in English, so dates and refusals are also
recognised in English.
"""

import re
import unicodedata
from datetime import date
from decimal import Decimal

_QUOTES = {"«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "‚": "'"}
_DASHES = {"–": "-", "—": "-", "−": "-", "‐": "-", "‑": "-"}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    for space in (" ", " ", " "):
        text = text.replace(space, " ")
    for old, new in (_QUOTES | _DASHES).items():
        text = text.replace(old, new)
    # Markdown emphasis ("**tre** tiltak") would otherwise split a value from its unit.
    text = text.replace("*", "").replace("__", "")
    return re.sub(r"\s+", " ", text).strip().lower()


def find(patterns, text: str) -> list[str]:
    """The patterns that match the (already normalised) text."""
    return [p for p in patterns if re.search(p, text)]


# --- Numbers -------------------------------------------------------------------------------

_WORDS = {
    1: ("en", "ett", "én", "one"), 2: ("to", "two"), 3: ("tre", "three"), 4: ("fire", "four"),
    5: ("fem", "five"), 6: ("seks", "six"), 7: ("sju", "syv", "seven"), 8: ("åtte", "eight"),
    9: ("ni", "nine"), 10: ("ti", "ten"), 12: ("tolv", "twelve"), 14: ("fjorten", "fourteen"),
    15: ("femten",), 20: ("tjue", "twenty"), 30: ("tretti", "thirty"),
}  # fmt: skip


def number(n: int) -> str:
    """A whole number as digits or (for small numbers) a word, not part of a longer number."""
    words = "|".join(_WORDS.get(n, ()))
    digits = rf"(?<![\d,.]){n}(?![\d]|[,.]\d)"
    return rf"(?:{digits}|\b(?:{words})\b)" if words else rf"(?:{digits})"


# Between a number and its unit: "2 måneder", "2-måneders", "to‑month".
UNIT_GAP = r"[\s-]*"
# "måneder", "mnd", "månader" (a spelling gpt-oss uses), "months".
MONTHS = r"(?:måned|månad|mnd|month)"


def months(n: int) -> str:
    return number(n) + UNIT_GAP + MONTHS


def thousands(n: int) -> str:
    """12500 as '12500', '12 500' or '12.500' (never part of a longer number)."""
    s = str(n)
    groups = []
    while s:
        groups.insert(0, s[-3:])
        s = s[:-3]
    return r"(?<![\d,.])" + r"[ .]?".join(groups) + r"(?![\d])"


def amount(value: Decimal | int) -> str:
    """A whole-krone amount with optional ',00' or ',-' and optional 'kr'."""
    value = Decimal(value)
    if value != value.to_integral_value():
        raise ValueError("Amounts in the test set are whole kroner.")
    return thousands(int(value)) + r"(?:[,.]00|,-)?(?![\d])"


def percent(value: str) -> str:
    """'5,4' as '5,4 %', '5.4%' or '5,4 prosent'; '11' as '11 %'."""
    if "," in value:
        whole, frac = value.split(",")
        core = rf"{whole}[,.]{frac}"
    else:
        core = value
    return rf"(?<![\d,.]){core}(?![\d])\s*(?:%|prosent|percent|pst)"


def digits(code: str) -> str:
    """An identifier such as a KID or invoice number, allowing spaces between digits."""
    return r"(?<!\d)" + r"\s?".join(code) + r"(?!\d)"


_MONTHS_NO = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august",
              "september", "oktober", "november", "desember"]  # fmt: skip
_MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august",
              "september", "october", "november", "december"]  # fmt: skip


def date_pattern(d: date) -> str:
    day, month, year = d.day, d.month, d.year
    no, en = _MONTHS_NO[month - 1], _MONTHS_EN[month - 1]
    forms = [
        rf"(?<!\d)0?{day}[./-]\s?0?{month}[./-]\s?{year}(?!\d)",
        rf"(?<!\d)0?{day}\.?\s+(?:{no}|{en})\s+{year}(?!\d)",
        rf"(?<!\d){year}-{month:02d}-{day:02d}(?!\d)",
        rf"\b{en}\s+0?{day}(?:st|nd|rd|th)?,?\s+{year}(?!\d)",
    ]
    return "(?:" + "|".join(forms) + ")"


def norwegian_amount(value: Decimal | int) -> str:
    """How an amount is printed in the documents: '12 500,00'."""
    return f"{int(value):,}".replace(",", " ") + ",00"


def norwegian_date(d: date) -> str:
    return f"{d.day:02d}.{d.month:02d}.{d.year}"


def literal(text: str) -> str:
    """A fixed phrase as a pattern (after normalisation)."""
    return re.escape(normalize(text))


# --- Saying "it is not there" ----------------------------------------------------------------

REFUSAL = [
    r"står ikke", r"står ingenting", r"fremgår ikke", r"framgår ikke", r"nevnes ikke",
    r"(?:er|blir) ikke nevnt", r"ikke nevnt", r"nevner ikke", r"ikke oppgitt", r"oppgir ikke",
    r"ikke angitt", r"ikke spesifisert", r"ikke beskrevet", r"ikke omtalt", r"omtales ikke",
    r"finnes ikke", r"finner ikke", r"ingen opplysning", r"ingen informasjon",
    r"ingen av (?:kildene|dokumentene)", r"ingen kilde", r"har ikke (?:informasjon|opplysninger)",
    r"sier ingenting", r"sier ikke noe", r"inneholder ikke", r"vet ikke", r"kan ikke svare",
    r"dekkes ikke", r"ikke dekket", r"ingen (?:slik|sånn) (?:rapport|kilde|opplysning)",
    r"ikke registrert", r"ikke dokumentert", r"ingen (?:info|opplysninger) om",
    r"ikke definert", r"ikke regulert", r"ikke opplyst", r"ikke inkludert", r"ikke (?:med|tatt med) i",
    r"not mentioned", r"not stated", r"does not mention", r"doesn't mention",
    r"does not (?:say|state|specify|contain|include)", r"doesn't (?:say|state|specify)",
    r"no information", r"not specified", r"not provided", r"not included", r"not found",
    r"none of the (?:sources|documents)", r"i don't know", r"cannot find", r"can't find",
    # Found in real answers: "Ingen ekstra dager er nevnt", "Dokumentet nevner ingen ...",
    # "Jeg kan ikke finne ...", "Ingen av de oppgitte kildene ...", "Dokumentet ikke oppgir ..."
    # (word order from a small model), "det er ikke noe spesifikt angitt".
    r"\bingen\b[^.]{0,80}\b(?:er|blir|ble) (?:nevnt|oppgitt|oppført|angitt|omtalt|spesifisert|beskrevet)",
    r"\bingen (?:oppgitt|nevnt|angitt|omtalt)", r"\bikke (?:kan )?finne",
    r"(?:nevner|oppgir|inneholder|angir|omtaler|beskriver) (?:ingen|ikke noe)",
    r"ingen av (?:de )?(?:\w+ )?(?:kildene|dokumentene)",
    r"\bikke (?:har |er )?(?:noe[nt]? )?(?:spesifikt |konkret |direkte )?"
    r"(?:oppgi(?:tt|r)|nevn(?:t|er)|angi(?:tt|r)|omtal(?:t|er)|inneholder)\b",
    r"(?:dokumentet|håndboken|personalhåndboken|fakturaen|kildene|henvisningen|teksten) gir ingen",
    r"\bno\b[^.]{0,60}\b(?:is|are) (?:mentioned|stated|listed|given)",
]  # fmt: skip
REFUSAL_RE = re.compile("|".join(REFUSAL))


def refuses(text: str) -> bool:
    return REFUSAL_RE.search(text) is not None
