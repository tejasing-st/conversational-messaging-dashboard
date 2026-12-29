"""Match names from a question to known keys, with closest-name suggestions (spec 4 R8).

Names match on either an option's label (e.g. "Paid Search") or its key (e.g. "paid_search"),
ignoring case and spaces. Suggestions use the standard library's difflib, so results are
deterministic and need no model call (FR-307).
"""

from difflib import get_close_matches
from typing import Any

CUTOFF = 0.6
MAX_SUGGESTIONS = 3


def _norm(text: str) -> str:
    """Lower-case text with every space removed."""
    return "".join(text.lower().split())


def resolve_name(name: str, options: list[dict[str, Any]]) -> str | None:
    """Return the key of the option whose label or key matches the name.

    Args:
        name: A name as written in the question or the model's reading.
        options: Known options, each {"key": ..., "label": ...}.

    Returns:
        The matching option's key, or None when nothing matches.
    """
    wanted = _norm(name)
    for option in options:
        if wanted in (_norm(option["key"]), _norm(option["label"])):
            return option["key"]
    return None


def suggest_names(name: str, options: list[dict[str, Any]]) -> list[str]:
    """Return up to 3 option labels close to the name, closest first.

    Args:
        name: The unknown name.
        options: Known options, each {"key": ..., "label": ...}.

    Returns:
        Labels at or above similarity 0.6; empty when nothing is close.
    """
    by_norm: dict[str, str] = {}
    for option in options:
        by_norm.setdefault(_norm(option["label"]), option["label"])
        by_norm.setdefault(_norm(option["key"]), option["label"])
    out: list[str] = []
    for match in get_close_matches(_norm(name), list(by_norm), n=len(by_norm), cutoff=CUTOFF):
        label = by_norm[match]
        if label not in out:
            out.append(label)
    return out[:MAX_SUGGESTIONS]
