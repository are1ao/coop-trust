"""Three-state decision: confirm / reject / abstain.

Physical evidence
-----------------
The ego vehicle may be able to verify a claimed position itself:

``positive``
    Ego's own sensing confirms an object there.
``negative``
    Ego's own sensing confirms the position is empty.
``none``
    Ego cannot judge (out of range, occluded, no data).

Physical evidence outranks vote counting when it is available:

* ``positive`` → confirm immediately.
* ``negative`` → reject if all supporters are inside dependency groups,
  otherwise fall back to discounting.
* ``none`` → decide purely on vote evidence (discounted support mass versus
  explicit opposition).

Abstention
----------
Three situations produce ``abstain`` rather than a verdict:

1. Support mass equals opposition (a tie).
2. Opposition is zero **and** the discounted support mass falls below
   ``min_support_mass``: one remaining vote against nobody is not
   corroboration, it is insufficient evidence.
3. (physical ``none``) same rule as 2, applied to the pure-vote path.

Abstaining is a deliberate outcome: a system that cannot tell whether an
object is real should say so instead of guessing.
"""

from .discount import conditional_discount
from .schema import CONFIRM, REJECT, ABSTAIN, Votes, Links

__all__ = [
    'E_POSITIVE', 'E_NEGATIVE', 'E_NONE',
    'MIN_SUPPORT_MASS',
    'decide',
    'explain',
]

E_POSITIVE = 'positive'
E_NEGATIVE = 'negative'
E_NONE = 'none'

MIN_SUPPORT_MASS = 2.0


def _result(votes, physical, against, support_mass, reason, detail,
            verdict):
    return verdict, {
        'physical': physical,
        'n_support': sum(1 for v in votes if v == 1),
        'n_against': against,
        'support': float(support_mass),
        'against': float(against),
        'reason': reason,
        'detail': detail,
    }


def decide(votes: Votes, links: Links, groups, physical: str = E_NONE,
           min_support_mass: float = MIN_SUPPORT_MASS):
    """Decide whether a claimed object exists.

    Parameters
    ----------
    votes:
        Per-source votes: 1 report, 0 denial, None unknown.
    links:
        Dependency links learned from verified history.
    groups:
        Dependency groups (sets of source indices).
    physical:
        Ego's own evidence: ``positive`` / ``negative`` / ``none``.
    min_support_mass:
        Minimum discounted support mass required to confirm when nobody
        explicitly denies the object.

    Returns
    -------
    ``(verdict, info)`` where verdict is ``1`` confirm, ``0`` reject,
    ``None`` abstain, and ``info`` carries the support/opposition split and
    the reasoning.
    """
    n_against = sum(1 for v in votes if v == 0)

    # --- 1. Physical evidence: positive wins outright ---------------------
    if physical == E_POSITIVE:
        return _result(votes, physical, n_against,
                       sum(1 for v in votes if v == 1),
                       'ego sensing confirms the object exists',
                       [], CONFIRM)

    # --- 2. Physical evidence: negative -----------------------------------
    if physical == E_NEGATIVE:
        supporters = [i for i, v in enumerate(votes) if v == 1]
        grouped = set()
        for g in groups:
            grouped.update(g)
        all_inside = bool(supporters) and all(i in grouped for i in supporters)
        if all_inside:
            return _result(votes, physical, n_against, 0.0,
                           'ego sensing says empty, and every supporter is in a '
                           'dependency group', [
                               {'all_support_in_group': True,
                                'group': sorted(grouped),
                                'n_support': len(supporters)}],
                           REJECT)
        # Supporters include a source outside the groups: fall through to
        # discounted voting (this branch also applies the support floor).
        mass, detail = conditional_discount(votes, links, groups)
        if n_against == 0 and mass < min_support_mass:
            return _result(votes, physical, n_against, mass,
                           f'ego sensing says empty; discounted support mass '
                           f'{mass:.2f} below floor {min_support_mass} with no '
                           f'opposition',
                           detail, ABSTAIN)
        if abs(mass - n_against) < 1e-9:
            return _result(votes, physical, n_against, mass,
                           'tie between discounted support and opposition',
                           detail, ABSTAIN)
        verdict = CONFIRM if mass > n_against else REJECT
        return _result(votes, physical, n_against, mass,
                       'ego sensing says empty; supporters include outside '
                       'sources, discounted voting applied',
                       detail, verdict)

    # --- 3. No physical evidence: discounted voting ------------------------
    mass, detail = conditional_discount(votes, links, groups)
    if n_against == 0 and mass < min_support_mass:
        return _result(votes, physical, n_against, mass,
                       f'no ego sensing; discounted support mass {mass:.2f} '
                       f'below floor {min_support_mass} with no opposition',
                       detail, ABSTAIN)
    if abs(mass - n_against) < 1e-9:
        return _result(votes, physical, n_against, mass,
                       'tie between discounted support and opposition',
                       detail, ABSTAIN)
    verdict = CONFIRM if mass > n_against else REJECT
    return _result(votes, physical, n_against, mass,
                   'no ego sensing; decision by discounted vote', detail,
                   verdict)


def explain(votes, links, groups, physical=E_NONE, **kwargs):
    """Return a human-readable explanation of :func:`decide`."""
    verdict, info = decide(votes, links, groups, physical, **kwargs)
    label = {CONFIRM: 'confirm', REJECT: 'reject', ABSTAIN: 'abstain'}[verdict]
    lines = [
        f'physical evidence: {info["physical"]}   verdict: {label}',
        f'  support {info["support"]:.2f} vs opposition {info["against"]:.0f}',
        f'  reason: {info["reason"]}',
    ]
    for d in info.get('detail', []):
        if d.get('all_support_in_group'):
            lines.append(
                f'  all {d["n_support"]} supporters are in group '
                f'{d["group"]} -> rejected on ego evidence')
        elif 'group' in d:
            verb = 'discounted' if d.get('discounted') else 'kept'
            lines.append(
                f'  group {d["group"]}: {d["inside"]} inside, '
                f'{d["outside_support"]} outside support(s), '
                f'{d["opp"]} opposing -> {verb} mass {d["mass"]:.2f}')
        else:
            lines.append(f'  {d["ungrouped"]} ungrouped support(s) '
                         f'-> mass {d["mass"]:.2f}')
    return '\n'.join(lines)
