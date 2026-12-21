"""coop_trust — trust assessment for cooperative perception under collusion.

This package estimates dependency structure among vehicles from independently
verified history, discounts the vote mass of groups that lack independent
support, and returns a three-state decision (confirm / reject / abstain)
together with a history-quality grade.

Quick start
-----------
>>> from coop_trust import decide, E_NONE
>>> votes = (1, 1, 1, 0, 0)          # three report, two deny
>>> links = {(0, 1): 1.0, (0, 2): 1.0, (1, 2): 1.0}
>>> groups = [{0, 1, 2}]
>>> decide(votes, links, groups, physical=E_NONE)[0]
0

The three vehicles that agree are known to depend on each other, so their
combined weight collapses to one vote against two denials -> reject.
"""

from .schema import (
    ABSTAIN, CONFIRM, REJECT, Votes, Links, Event, Vote,
)
from .dependency import (
    association_links, direct_groups,
    MIN_JOINT, UNION_THRESHOLD, FULL_STRENGTH_AT,
)
from .discount import (
    conditional_discount, group_opposition, group_strength,
    outside_supporters,
)
from .decide import (
    decide, explain, E_POSITIVE, E_NEGATIVE, E_NONE, MIN_SUPPORT_MASS,
)
from .confidence import (
    HistoryQuality, estimate_quality, assign_grade, grade_verdict,
    GRADE_HIGH, GRADE_MEDIUM, GRADE_LOW,
    HIGH_THRESHOLD, MEDIUM_THRESHOLD,
)

__all__ = [
    # schema
    'Vote', 'Votes', 'Event', 'Links',
    'CONFIRM', 'REJECT', 'ABSTAIN',
    # dependency
    'association_links', 'direct_groups',
    'MIN_JOINT', 'UNION_THRESHOLD', 'FULL_STRENGTH_AT',
    # discount
    'conditional_discount', 'group_opposition', 'group_strength',
    'outside_supporters',
    # decision
    'decide', 'explain', 'E_POSITIVE', 'E_NEGATIVE', 'E_NONE',
    'MIN_SUPPORT_MASS',
    # confidence
    'HistoryQuality', 'estimate_quality', 'assign_grade', 'grade_verdict',
    'GRADE_HIGH', 'GRADE_MEDIUM', 'GRADE_LOW',
    'HIGH_THRESHOLD', 'MEDIUM_THRESHOLD',
]

__version__ = '0.1.0'
