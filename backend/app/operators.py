<<<<<<< HEAD
import csv
import re
import unicodedata
from pathlib import Path
=======
import re
>>>>>>> origin/main
from typing import Literal, get_args

Operator = Literal["orange", "inwi", "iam"]
OperatorFilter = Operator | Literal["auto", "all"] | None
INWI_FAQ_KEY = "inwi_money_faq"
INWI_FAQ_URL = "https://inwi.ma/fr/faq"


AUTO_MODES = (None, "all", "auto")
_ALIASES = {
    "orange": r"orange(?:[\s-]*money)?|اورنج|اورانج",
    "inwi": r"(?:my)?inwi(?:[\s-]*money)?|flexi|انوي|اينوي|فليكسي",
    "iam": r"iam|mt[\s-]*cash|maroc[\s-]*telecom|اتصالات\s+المغرب|ام\s*تي\s*كاش",
}


def detect_operators(question: str) -> tuple[Operator, ...]:
    normalized = unicodedata.normalize("NFKD", question.casefold())
    text = "".join(c for c in normalized if not unicodedata.combining(c))
    return tuple(op for op, aliases in _ALIASES.items()
                 if re.search(rf"\b(?:{aliases})\b", text))


def _verified_sources():
    registry = Path(__file__).resolve().parents[2] / "data" / "sources.csv"
    with registry.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            op = row.get("operator") or "orange"
            key, url = row["source_key"], row["source_url"]
            if not url.startswith("https://") or "draft" in row["doc_version"].lower():
                continue
            if op == "inwi" and (key, url) != (INWI_FAQ_KEY, INWI_FAQ_URL):
                continue
            if op in get_args(Operator):
                yield op, key, url


VERIFIED_SOURCES = tuple(_verified_sources())


def matches_official_source(scope: OperatorFilter, operator: str | None,
                            source_key: str | None, url: str | None) -> bool:
    return (scope in AUTO_MODES or scope == operator) and (
        operator, source_key, url
    ) in VERIFIED_SOURCES

_OPERATOR_MENTIONS = {
    "orange": re.compile(
        r"(?<!\w)(?:orange(?:\s+money)?|أورنج(?:\s+موني)?|اورنج(?:\s+موني)?|"
        r"أورانج(?:\s+موني)?|اورانج(?:\s+موني)?)(?!\w)",
        re.IGNORECASE,
    ),
    "inwi": re.compile(
        r"(?<!\w)(?:inwi(?:\s+money)?|إنوي(?:\s+موني)?|انوي(?:\s+موني)?)(?!\w)",
        re.IGNORECASE,
    ),
    "iam": re.compile(
        r"(?<!\w)(?:mt[\s-]*cash|maroc\s+telecom|iam|اتصالات\s+المغرب)(?!\w)",
        re.IGNORECASE,
    ),
}


def resolve_operator(question: str, requested: OperatorFilter = "all") -> OperatorFilter:
    if requested != "all":
        return requested
    matches = [
        operator for operator, pattern in _OPERATOR_MENTIONS.items()
        if pattern.search(question)
    ]
    return matches[0] if len(matches) == 1 else "all"


def validate_operator(value: str) -> Operator:
    if value not in get_args(Operator):
        raise ValueError(f"Invalid operator: {value!r}")
    return value
