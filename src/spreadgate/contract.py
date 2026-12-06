"""Refusals and the enforced replicate contract.

A refusal is a computed result, not an error of the library: the caller
receives a machine-readable code (A1-A8) and a human-readable reason.
"""
from __future__ import annotations


class Refusal(Exception):
    """Raised when the tool refuses to produce an estimate."""

    def __init__(self, code: str, reason: str):
        self.code = code
        self.reason = reason
        super().__init__(f"{code}: {reason}")


ONE_DRAW_SCOPE = "none / one draw"


def validate_replicate_scope(replicate_scope, *, has_config: bool,
                             has_replicates: bool) -> dict:
    """Validate an explicit replicate declaration.

    This function is part of the enforced contract: there is deliberately
    no default value for ``replicate_scope`` anywhere in the public API.
    Any scope other than ``seed_only`` mixes configurations into the
    replicates and therefore requires a ``config`` column (refusal A8).
    """
    if replicate_scope is None or str(replicate_scope).strip() == "":
        raise Refusal("A8", "replicate_scope must be declared explicitly; "
                            "there is no default.")
    scope = str(replicate_scope)
    if not has_replicates:
        raise Refusal("A5", "a replicate scope was declared but the data "
                            "carry no replicate column / no unit has more "
                            "than one replicate.")
    if scope != "seed_only" and not has_config:
        raise Refusal("A8", f"replicate_scope={scope!r} is not 'seed_only' "
                            "but the data have no config column; replicates "
                            "that span configurations cannot be pooled "
                            "without a config column.")
    return {"replicate_scope": scope, "has_config": bool(has_config),
            "config_required": scope != "seed_only"}
