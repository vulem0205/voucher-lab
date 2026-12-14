"""Projection of frozen aggregate results into a fixed, typed dashboard contract."""
import contextlib
import io
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from policy.scenario import parse_cost, rows
from policy.verify import COMPLETED, verify

EVIDENCE = Path(__file__).resolve().parents[1]/"docs/phase05"
POLICIES = ("U", "R", "random")


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    capacity: int = Field(description="Percentage of eligible rows, one of 5, 10, 20, 40")
    value: float = Field(ge=1e-9, le=1e9, description="Hypothetical value per additional response")
    cost: float = Field(ge=0, le=1e9, description="Hypothetical cost per assignment")

    @field_validator("cost", mode="before")
    @classmethod
    def representable_cost(cls, value):
        return parse_cost(value) if isinstance(value, str) else value

    @field_validator("capacity")
    @classmethod
    def registered_capacity(cls, value):
        if value not in (5, 10, 20, 40):
            raise ValueError("Unregistered capacity")
        return value


class Estimate(BaseModel):
    point: float
    ci: tuple[float, float]


class Allocation(BaseModel):
    slots: int
    common: int
    swaps: int
    per_swap: Estimate
    observed: Estimate


class Price(BaseModel):
    gain: float
    spend: float
    net: float
    interval: tuple[float, float] | None
    break_even_ratio: float | None
    cost_per_incremental: float | None


class Method(BaseModel):
    u_minus_r: Estimate
    u_minus_random: Estimate
    r_minus_random: Estimate
    policies: dict[Literal["U", "R", "random"], Price]


class Scenario(BaseModel):
    receipt: str
    unit: Literal["per_10000_eligible"]
    hypothetical: Literal[True]
    primary_capacity: Literal[20]
    n: int
    primary: Estimate
    current: Allocation
    inputs: Inputs
    methods: dict[str, Method]


class Snapshot:
    """Read once before accepting requests. Contains no model or row data."""

    def __init__(self, directory=EVIDENCE):
        # The existing verifier prints a success message for its CLI.
        with contextlib.redirect_stdout(io.StringIO()):
            self.summary, _, self.economics = verify(directory)

    def scenario(self, inputs):
        summary = self.summary
        pct = str(inputs.capacity)
        raw = summary["raw"][pct]
        prices = rows(summary, self.economics, inputs.capacity, inputs.value, inputs.cost)
        by_key = {(r["method"], r["policy"]): r for r in prices}
        methods = {}
        for name, source in summary["methods"].items():
            if name in summary["identical_clipped"]:
                continue
            b = source["budgets"][pct]
            methods[name] = Method(
                u_minus_r=b["U_minus_R"], u_minus_random=b["U"]["vs_random"],
                r_minus_random=b["R"]["vs_random"],
                policies={p: Price.model_validate(by_key[name, p]) for p in POLICIES})
        return Scenario(
            receipt=COMPLETED, unit="per_10000_eligible", hypothetical=True,
            n=summary["n"], inputs=inputs, primary_capacity=20,
            primary=summary["raw"]["20"]["D"],
            current=Allocation(slots=raw["k"], common=raw["common"], swaps=raw["swaps"]["point"],
                               per_swap=raw["per_swap"], observed=raw["D"]),
            methods=methods)
