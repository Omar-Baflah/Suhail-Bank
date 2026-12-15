"""Only bounded structured parameters cross the SDK boundary."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Name = Annotated[str, Field(min_length=1, max_length=100)]
Period = Name | dict[str, Name]
Value = (
    Name
    | int
    | Annotated[list[Name], Field(min_length=1, max_length=12)]
    | dict[str, int | float]
)


class Describe(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    dataset: Name | None = None


class Common(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    filters: dict[str, Value] = Field(default_factory=dict, max_length=14)
    period: Period | None = None
    as_of: Name | None = None


class Aggregate(Common):
    dataset: Name
    operation: Name
    field: Name | None = None
    group_by: Name | None = None


class KPI(Common):
    metric: Name


class Compare(KPI):
    period: Period
    period2: Period


ACTIONS = {
    "describe_dataset": Describe,
    "aggregate": Aggregate,
    "compute_kpi": KPI,
    "compare_periods": Compare,
}
