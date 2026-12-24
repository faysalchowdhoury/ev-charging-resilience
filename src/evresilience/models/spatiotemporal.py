"""Deep spatiotemporal models are GATED. No torch import exists in this package.

The gate returns reasons; ``build_spatiotemporal_model`` refuses unless every condition holds.
A model implementation is intentionally not provided until the gate has been passed on real data.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)


def deep_learning_gate(
    *,
    n_sites: int,
    median_steps_per_site: int,
    target_is_observed_and_defined: bool,
    baselines_implemented_and_reported: bool,
    documented_rationale: str | None,
    spatial_holdout_available: bool,
    temporal_holdout_available: bool,
    min_sites: int,
    min_steps_per_site: int,
) -> GateResult:
    r: list[str] = []
    if n_sites < min_sites:
        r.append(f"n_sites {n_sites} < {min_sites}")
    if median_steps_per_site < min_steps_per_site:
        r.append(f"median steps/site {median_steps_per_site} < {min_steps_per_site}")
    if not target_is_observed_and_defined:
        r.append("target is not an observed, well-defined outcome")
    if not baselines_implemented_and_reported:
        r.append("baselines not implemented and reported")
    if not documented_rationale:
        r.append("no pre-registered/documented reason to expect value")
    if not spatial_holdout_available:
        r.append("no spatial holdout evaluation")
    if not temporal_holdout_available:
        r.append("no temporal holdout evaluation")
    return GateResult(passed=not r, reasons=r)


def build_spatiotemporal_model(gate: GateResult):
    if not gate.passed:
        raise RuntimeError("deep-learning gate not passed: " + "; ".join(gate.reasons))
    raise NotImplementedError(
        "Gate passed, but no spatiotemporal model is implemented. Add one only after the "
        "baselines are reported on the real data."
    )
