"""Discounted support mass: treat a dependency group as one witness.

Why discount at all
-------------------
Five colluding vehicles reporting the same fabricated object would otherwise
count as five independent votes.  If the group is known to be dependent, its
combined weight should collapse toward that of a single witness.

The discount
------------
For a group with ``n`` supporting votes and mean link strength ``s`` (in
``[0, 1]``), the group's support mass is

    mass = 1 + (n - 1) * (1 - s)

* ``s = 0`` (weak dependency)  → ``mass = n`` (no discount)
* ``s = 1`` (certain collusion) → ``mass = 1`` (collapses to one vote)

When to discount (important)
----------------------------
Discounting is **conditional**, and this is where a naive design fails.

If the group is the *only* thing supporting an object, that support is
exactly what collusion looks like — discount it.

If an *outside* source independently reports the same object, the group's
claim is corroborated by a source that does not share its dependency
structure — do **not** discount.

So the condition is **"no independent support outside the group"**, *not*
"no opposition".  A design that discounts only when outside sources object
will fail on the ``k:0`` case (many colluders reporting, nobody able to see
the location): there is nobody to object, so the colluders keep full weight.
"""

from itertools import combinations

from .schema import Votes, Links

__all__ = [
    'group_opposition',
    'outside_supporters',
    'conditional_discount',
    'group_strength',
]


def group_strength(group, links: Links) -> float:
    """Mean link strength among members of a group (0 if no internal links)."""
    pairs = [(a, b) for a, b in combinations(sorted(group), 2)
             if (a, b) in links or (b, a) in links]
    if not pairs:
        return 0.0
    return sum(links.get(p, links.get((p[1], p[0]), 0.0))
               for p in pairs) / len(pairs)


def group_opposition(votes: Votes, group) -> int:
    """Number of outside sources that explicitly deny the object (vote 0)."""
    members = set(group)
    return sum(1 for i, v in enumerate(votes) if v == 0 and i not in members)


def outside_supporters(votes: Votes, group) -> list:
    """Sources outside the group that report the object (vote 1)."""
    members = set(group)
    return [i for i, v in enumerate(votes) if v == 1 and i not in members]


def conditional_discount(votes: Votes, links: Links, groups,
                         min_outside_opposition: int = 1) -> tuple:
    """Compute support mass, discounting groups that lack outside support.

    Parameters
    ----------
    votes:
        Per-source votes (1 / 0 / None).
    links:
        Dependency links between sources.
    groups:
        Dependency groups (iterable of sets) — see
        :func:`coop_trust.dependency.direct_groups`.
    min_outside_opposition:
        Kept for API compatibility with earlier versions.  The current rule
        does not use it: discounting is driven by the absence of outside
        **support**, not by opposition.

    Returns
    -------
    ``(mass, detail)`` where ``detail`` is a list of per-group dicts
    recording whether the group was discounted and how its mass was computed.
    """
    support = [i for i, v in enumerate(votes) if v == 1]
    mass = 0.0
    detail = []
    grouped = set()

    for group in groups:
        inside = [i for i in support if i in group]
        if not inside:
            continue
        grouped.update(inside)

        outside = outside_supporters(votes, group)
        strength = group_strength(group, links)
        opp = group_opposition(votes, group)

        if not outside:
            # No independent corroboration outside the group.
            discounted = 1.0 + (len(inside) - 1) * (1.0 - strength)
            mass += discounted
            detail.append({
                'group': sorted(group),
                'inside': len(inside),
                'outside_support': 0,
                'opp': opp,
                'strength': strength,
                'mass': discounted,
                'discounted': True,
                'reason': 'no independent support outside the group',
            })
        else:
            mass += len(inside)
            detail.append({
                'group': sorted(group),
                'inside': len(inside),
                'outside_support': len(outside),
                'opp': opp,
                'strength': strength,
                'mass': float(len(inside)),
                'discounted': False,
                'reason': f'{len(outside)} independent supporter(s) outside',
            })

    ungrouped = [i for i in support if i not in grouped]
    if ungrouped:
        mass += len(ungrouped)
        detail.append({'ungrouped': len(ungrouped),
                       'mass': float(len(ungrouped))})

    return mass, detail
