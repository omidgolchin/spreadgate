"""Refusals and the enforced replicate contract.

A refusal is a computed result, not an error of the library: the caller
receives a machine-readable code (A1-A10) and a human-readable reason.
"""
from __future__ import annotations

import re


class Refusal(Exception):
    """Raised when the tool refuses to produce an estimate.

    A refusal is a computed result, not a library error: the data
    cannot support the estimate under the package's validated
    rules. Every refusal carries a machine-readable ``code`` and a
    human-readable ``reason`` that says what to do instead.

    Attributes
    ----------
    code : str
        The refusal code: one of A1, A5, A6, A7, A8 (A4, A9 and
        A10 are computed abstentions inside a report, not raised
        refusals).
    reason : str
        Why the package refused, and what to declare or change.

    Examples
    --------
    >>> import pandas as pd
    >>> import spreadgate as sg
    >>> df = pd.DataFrame({
    ...     "unit_id": [1, 1, 2, 2],
    ...     "source": ["real", "sim", "real", "sim"],
    ...     "replicate": [1, 1, 1, 1],
    ...     "value": [1.0, 0.9, 2.0, 1.7]})
    >>> try:
    ...     sg.build_f1_report(df)  # no replicate_scope declared
    ... except sg.Refusal as r:
    ...     print(r.code)
    A8
    """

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

#: Message for every non-``seed_only`` scope in v0.1.1: the
#: seed+<dimension> path is not validated in this version, so it
#: refuses (A8) regardless of whether a config column is present.
NON_SEED_ONLY_NOT_VALIDATED = (
    "the seed+<dimension> path is not validated in this version; "
    "declare seed_only within a single configuration, or run each "
    "configuration separately")

_SCOPE_GUIDANCE = (
    "declare replicate_scope='seed_only' if the replicates are "
    "repeated draws under a single configuration. There is no "
    "default. In this version every non-seed_only scope refuses: "
    + NON_SEED_ONLY_NOT_VALIDATED + ".")


def validate_replicate_scope(replicate_scope: str, *, has_config: bool,
                             has_replicates: bool) -> dict:
    """Validate an explicit replicate declaration.

    This function is part of the enforced contract: there is
    deliberately no default value for ``replicate_scope`` anywhere in
    the public API. The declaration must be on the whitelist
    (``seed_only`` or ``seed+<dimension>``).

    v0.1.1 behaviour: every non-``seed_only`` scope refuses (A8)
    with the not-validated message, whether or not a ``config``
    column is present. The scope refusal fires BEFORE the
    replicate-presence check, so a one-draw-per-prompt design
    (each draw its own prompt, one draw per cell) refuses with
    the same A8 message, not the 'no replicates' A5. The
    config-pooling code in f1.py remains but is unreachable from
    the public API in this version.

    Parameters
    ----------
    replicate_scope : str
        The caller's declaration: ``"seed_only"`` (replicates are
        repeated draws under a single configuration) or
        ``"seed+<dimension>"`` (e.g. ``"seed+prompt"``).
    has_config : bool
        Whether the input table carries a ``config`` column.
    has_replicates : bool
        Whether the input table carries a ``replicate`` column.

    Returns
    -------
    dict
        ``{"replicate_scope": ..., "has_config": ...,
        "config_required": False}`` for an accepted declaration.

    Raises
    ------
    Refusal
        A8 if the declaration is missing, off the whitelist, or a
        non-``seed_only`` scope (not validated in this version);
        A5 if a scope was declared but the data carry no
        replicates.

    Examples
    --------
    >>> from spreadgate.contract import validate_replicate_scope
    >>> out = validate_replicate_scope(
    ...     "seed_only", has_config=False, has_replicates=True)
    >>> out["replicate_scope"], out["config_required"]
    ('seed_only', False)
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
    if scope != "seed_only":
        # v0.1.1: seed+<dimension> is not validated — refuse (A8)
        # before any replicate/config check.
        raise Refusal("A8", f"replicate_scope={scope!r}: "
                            f"{NON_SEED_ONLY_NOT_VALIDATED}.")
    if not has_replicates:
        raise Refusal("A5", "a replicate scope was declared but the data "
                            "carry no replicate column / no unit has more "
                            "than one replicate.")
    return {"replicate_scope": scope, "has_config": bool(has_config),
            "config_required": False}
