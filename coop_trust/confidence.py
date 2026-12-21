"""History-quality grading: know when you cannot judge.

Motivation
----------
Decision quality depends on history quality: a single wrong historical label
(or a spurious dependency link learned from bad history) can make the
association discount innocent reports.  The exact noise curve is being
re-measured on the corrected scenario generator; see ``docs/results.md``.

A system that cannot tell whether an object is real should abstain — and a
system should be able to tell *whether its own history is good enough* to
make that call.

History quality
---------------
Two signals are combined:

``verification_rate``
    Fraction of history entries with a usable independent verification.
*This signal alone is not enough*: a dataset can be dense with verified
events while their labels are wrong, so verification rate stays high while
the evidence is unreliable.

``link_strength``
    Mean strength of admitted dependency links.  This is the sensitive
    signal: verification noise degrades shared-error statistics quickly.

The weights below were set from measurement: link strength dominates because
verification rate stays near 100% even under heavy noise.

Grades
------
``high``
    Trustworthy history — normal three-state output.
``medium``
    Degraded history — confirmations are downgraded to abstain.
``low``
    Untrustworthy history — everything abstains.
"""

import numpy as np

__all__ = [
    'HistoryQuality', 'estimate_quality', 'assign_grade', 'grade_verdict',
    'HIGH_THRESHOLD', 'MEDIUM_THRESHOLD',
    'GRADE_HIGH', 'GRADE_MEDIUM', 'GRADE_LOW',
]

GRADE_HIGH = 'high'
GRADE_MEDIUM = 'medium'
GRADE_LOW = 'low'

HIGH_THRESHOLD = 0.95
MEDIUM_THRESHOLD = 0.85

LINK_STRENGTH_WEIGHT = 0.85
VERIFICATION_WEIGHT = 0.15


class HistoryQuality:
    """Decomposed history-quality measurement."""

    __slots__ = ('verification_rate', 'link_strength', 'n_links',
                 'n_events', 'n_verified', 'quality', 'grade')

    def __init__(self, verification_rate, link_strength, n_links, n_events,
                 n_verified, quality, grade):
        self.verification_rate = verification_rate
        self.link_strength = link_strength
        self.n_links = n_links
        self.n_events = n_events
        self.n_verified = n_verified
        self.quality = quality
        self.grade = grade

    def __repr__(self):
        return (f'HistoryQuality(quality={self.quality:.2f}, '
                f'grade={self.grade!r}, verification_rate='
                f'{self.verification_rate:.2f}, link_strength='
                f'{self.link_strength:.2f}, n_links={self.n_links})')


def estimate_quality(history, links, sources=None) -> HistoryQuality:
    """Estimate history quality from verified events and learned links.

    Parameters
    ----------
    history:
        Iterable of ``(votes, label)`` events.
    links:
        Dependency links learned from that history.
    sources:
        Optional set of source indices.  When given, only links between these
        sources are counted (useful when grading evidence about a suspected
        group).
    """
    n_events = 0
    n_verified = 0
    for votes, label in history:
        n_events += 1
        informative = sum(1 for v in votes if v is not None)
        if informative >= 2 and label in (0, 1):
            n_verified += 1

    verification_rate = n_verified / n_events if n_events else 0.0

    if sources is not None:
        rel = {p: s for p, s in links.items()
               if p[0] in sources and p[1] in sources}
    else:
        rel = links

    n_links = len(rel)
    link_strength = (float(np.mean(list(rel.values()))) if rel else 0.0)

    quality = (LINK_STRENGTH_WEIGHT * link_strength
               + VERIFICATION_WEIGHT * verification_rate)
    grade = assign_grade(quality)

    return HistoryQuality(verification_rate, link_strength, n_links,
                          n_events, n_verified, quality, grade)


def assign_grade(quality: float) -> str:
    """Map a [0,1] quality score to high / medium / low."""
    if quality >= HIGH_THRESHOLD:
        return GRADE_HIGH
    if quality >= MEDIUM_THRESHOLD:
        return GRADE_MEDIUM
    return GRADE_LOW


def grade_verdict(verdict, grade: str):
    """Adjust a verdict according to history-quality grade.

    * low    — force abstain
    * medium — downgrade confirmation to abstain (rejection carries its own
               uncertainty and is kept)
    * high   — return the verdict unchanged
    """
    if grade == GRADE_LOW:
        return None, grade, 'history quality low; forced abstention'
    if grade == GRADE_MEDIUM:
        if verdict == 1:
            return (None, grade,
                    'history quality medium; confirmation downgraded to '
                    'abstention')
        return (verdict, grade,
                'history quality medium; conservative verdict kept')
    return verdict, grade, 'normal'
