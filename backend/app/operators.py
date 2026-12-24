from typing import Literal, get_args

Operator = Literal["orange", "inwi", "iam"]
OperatorFilter = Operator | Literal["all"] | None


def validate_operator(value: str) -> Operator:
    if value not in get_args(Operator):
        raise ValueError(f"Invalid operator: {value!r}")
    return value
