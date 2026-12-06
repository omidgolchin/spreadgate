"""Refusals and the enforced replicate contract.

A refusal is a computed result, not an error of the library: the caller
receives a machine-readable code (A1-A10) and a human-readable reason.
"""
from __future__ import annotations

import re


class Refusal(Exception):
    """Raised when the tool refuses to produce an estimate."""

    def __init__(self, code: str, reason: str):
        self.code = code
        self.reason = reason
        super().__init__(f"{code}: {reason}")


ONE_DRAW_SCOPE = "none / one draw"

#: The whitelist of allowed replicate-scope declarations. A scope is
#: either ``seed_only`` (replicates are repeated draws under a single
#: configuration) or ``seed+<dimension>`` (replicates span one named
#: configuration dimension, e.g. ``seed+prompt``), where <dimension>
#: is a lowercase identifier. Anything else is refused (A8): a
#: free-text scope cannot be checked against the data.
_SCOPE_RE = re.compile(r"^seed\+[a-z][a-z0-9_]*$")

ALLOWED_SCOPES = ("seed_only", "seed+<dimension>")

_SCOPE_GUIDANCE = (
    "declare replicate_scope='seed_only' if the replicates are "
    "repeated draws under a single configuration, or "
    "replicate_scope='seed+<dimension>' (e.g. 'seed+prompt') if the "
    "replicates span a configuration dimension — that form requires "
    "a config column. There is no default.")


def validate_replicate_scope(replicate_scope: str, *, has_config: bool,
                             has_replicates: bool) -> dict:
    """Validate an explicit replicate declaration.

    This function is part of the enforced contract: there is
    deliberately no default value for ``replicate_scope`` anywhere in
    the public API. The declaration must be on the whitelist
    (``seed_only`` or ``seed+<dimension>``); any scope other than
    ``seed_only`` mixes configurations into the replicates and
    therefore requires a ``config`` column (refusal A8).
    """
    if replicate_scope is None or str(replicate_scope).strip() == "":
        raise Refusal("A8", "replicate_scope must be declared "
                            f"explicitly; {_SCOPE_GUIDANCE}")
    scope = str(replicate_scope)
    if scope != "seed_only" and not _SCOPE_RE.match(scope):
        raise Refusal("A8", f"replicate_scope={scope!r} is not an "
                            "allowed declaration; allowed values are "
                            "'seed_only' or 'seed+<dimension>' "
                            "(e.g. 'seed+prompt'). "
                            f"{_SCOPE_GUIDANCE}")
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
