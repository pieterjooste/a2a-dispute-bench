"""JSON Schema and semantic validator for a2a-dispute-bench/scenario/v1."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .mapping import IssueSpec, Orientation, TOL

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "scenario.v1.schema.json"

_ORIENTATION_MAP: dict[str, Orientation] = {
    "higher_is_better_for_claimant": "higher",
    "lower_is_better_for_claimant": "lower",
}


def load_scenario_schema() -> dict[str, Any]:
    with SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def scenario_to_issue_specs(scenario: dict[str, Any]) -> list[IssueSpec]:
    """Convert validated scenario issues into mapping.IssueSpec objects."""
    specs: list[IssueSpec] = []
    for raw in scenario["issues"]:
        obligor_raw = raw.get("obligor", "respondent")
        obligor = "claimant" if obligor_raw == "claimant" else "respondent"
        specs.append(
            IssueSpec(
                id=raw["id"],
                label=raw.get("label", raw["id"]),
                unit=raw.get("unit", "units"),
                min=float(raw["min"]),
                max=float(raw["max"]),
                step=float(raw["step"]),
                claimant_prefers=_ORIENTATION_MAP[raw["orientation"]],
                obligor=obligor,
            )
        )
    return specs


def validate_scenario(scenario: dict[str, Any]) -> None:
    """Validate structural JSON Schema AND domain invariants (grid, weights, bounds)."""
    validator = Draft202012Validator(load_scenario_schema())
    errors = sorted(validator.iter_errors(scenario), key=lambda e: list(e.path))
    if errors:
        msgs = "; ".join(f"{'.'.join(str(p) for p in e.path) or '<root>'}: {e.message}" for e in errors)
        raise ValueError(f"Schema validation failed: {msgs}")

    issue_ids: list[str] = []
    specs: dict[str, IssueSpec] = {}
    for raw in scenario["issues"]:
        if raw["id"] in specs:
            raise ValueError(f"Duplicate issue id: {raw['id']}")
        obligor_raw = raw.get("obligor", "respondent")
        obligor = "claimant" if obligor_raw == "claimant" else "respondent"
        spec = IssueSpec(
            id=raw["id"],
            label=raw.get("label", raw["id"]),
            unit=raw.get("unit", "units"),
            min=float(raw["min"]),
            max=float(raw["max"]),
            step=float(raw["step"]),
            claimant_prefers=_ORIENTATION_MAP[raw["orientation"]],
            obligor=obligor,
        )
        issue_ids.append(spec.id)
        specs[spec.id] = spec

    expected_keys = set(issue_ids)
    for side in ("claimant", "respondent"):
        prof = scenario[side]
        weights = prof["weights"]
        if set(weights.keys()) != expected_keys:
            raise ValueError(f"{side}.weights keys {set(weights.keys())} != issue ids {expected_keys}")
        wsum = sum(float(v) for v in weights.values())
        if not math.isclose(wsum, 1.0, abs_tol=1e-5):
            raise ValueError(f"{side}.weights must sum to 1.0 (got {wsum})")
        for bounds_field in ("mandateBounds", "determinationBounds"):
            if bounds_field in prof:
                for iid, b in prof[bounds_field].items():
                    if iid not in specs:
                        raise ValueError(f"{side}.{bounds_field} references unknown issue {iid}")
                    if b["max"] < b["min"] - TOL:
                        raise ValueError(f"{side}.{bounds_field}.{iid}: max < min")
                    if b["min"] < specs[iid].min - TOL or b["max"] > specs[iid].max + TOL:
                        raise ValueError(f"{side}.{bounds_field}.{iid} exceeds issue domain")
