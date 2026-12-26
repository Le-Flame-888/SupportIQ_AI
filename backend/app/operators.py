import re
from typing import Literal, get_args

Operator = Literal["orange", "inwi", "iam"]
OperatorFilter = Operator | Literal["all"] | None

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
