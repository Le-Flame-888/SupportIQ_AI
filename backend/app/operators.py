from typing import Literal, get_args

Operator = Literal["orange", "inwi", "iam"]
OperatorFilter = Operator | Literal["all"] | None
INWI_FAQ_KEY = "inwi_money_faq"
INWI_FAQ_URL = "https://inwi.ma/fr/faq"


def matches_official_source(scope: OperatorFilter, operator: str | None,
                            source_key: str | None, url: str | None) -> bool:
    if operator not in get_args(Operator) or scope not in (None, "all", operator):
        return False
    return operator != "inwi" or (source_key == INWI_FAQ_KEY and url == INWI_FAQ_URL)


def validate_operator(value: str) -> Operator:
    if value not in get_args(Operator):
        raise ValueError(f"Invalid operator: {value!r}")
    return value
