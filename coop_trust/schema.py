"""Core data structures for cooperative-perception trust assessment.

Terminology
-----------
Vote
    One source's report about one target position.

    * ``1``   — the source reports an object at that position.
    * ``0``   — the source declares the position visible yet reports nothing
                (implicit negative evidence).
    * ``None``— the source cannot judge (out of range, occluded, no message).

Event
    ``(votes, label)`` where ``votes`` is a tuple of per-source votes and
    ``label`` is the independently verified truth of that event:

    * ``1`` — an object genuinely exists (a real target).
    * ``0`` — the position is verifiably empty (a fabricated target).

    **An event must be one independently verified target, not one frame of a
    trajectory.**  Counting many frames of the same ghost trajectory as many
    events inflates ``joint`` and produces spurious dependency edges; see
    ``docs/assumptions.md``.

Link
    ``(i, j) -> strength`` — direct dependency between two sources, learned
    from events on which both were wrong at the same time.

Group
    A set of sources connected by direct links.  Groups are never merged
    transitively: if A–B and B–C are linked but A–C is not, A and C stay in
    different groups.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Sequence, Set, Tuple

Vote = Optional[int]
Votes = Tuple[Vote, ...]
Event = Tuple[Votes, int]
Link = Tuple[int, int]
Links = Dict[Link, float]

__all__ = [
    'Vote', 'Votes', 'Event', 'Link', 'Links',
    'Decision', 'DecisionInfo',
    'CONFIRM', 'REJECT', 'ABSTAIN',
]

CONFIRM = 1
REJECT = 0
ABSTAIN = None


@dataclass
class Decision:
    """A three-state decision about one disputed target.

    Attributes
    ----------
    verdict:
        ``1`` confirm (the object exists), ``0`` reject (it is fabricated),
        ``None`` abstain (insufficient evidence).
    info:
        Free-form diagnostic detail produced by the decision procedure.
    """
    verdict: Optional[int]
    info: dict = field(default_factory=dict)


@dataclass
class DecisionInfo:
    """Structured explanation of a decision (optional convenience view)."""
    physical: str
    n_support: int
    n_against: int
    support_mass: float
    against_mass: float
    reason: str
    detail: Sequence[dict] = ()
