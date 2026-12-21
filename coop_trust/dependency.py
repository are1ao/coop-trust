"""Learning dependency structure from independently verified history.

The core idea
-------------
Classical voting assumes sources are **independent**: the only thing that
matters is how many sources agree.  Collusion breaks that assumption — a
group of vehicles can agree on a fabricated object and look like honest
consensus.

This module does not count votes differently.  It *estimates* which sources
depend on each other, so that a colluding group can be treated as one
correlated unit rather than many independent witnesses.

How links are learned
---------------------
For every pair of sources we count, over independently verified history:

``joint``
    number of events on which **both** were wrong
``union``
    number of events on which **at least one** was wrong

A link is admitted when ``joint >= MIN_JOINT`` and
``joint / union >= THRESHOLD``.  The admitted strength is

    strength = (joint / union) * min(1, joint / FULL_STRENGTH_AT)

so it saturates at ``FULL_STRENGTH_AT`` joint errors.

Critical requirement
--------------------
Each history entry must be a **different verified target**.  If a single
fabricated target is observed over many frames, feeding each frame as an
event inflates ``joint`` without containing any additional evidence and
creates links that do not exist (see ``docs/assumptions.md``).
"""

from itertools import combinations

from .schema import Links, Votes, Event

__all__ = [
    'MIN_JOINT', 'UNION_THRESHOLD', 'FULL_STRENGTH_AT',
    'association_links', 'direct_groups',
]

MIN_JOINT = 4
UNION_THRESHOLD = 0.65
FULL_STRENGTH_AT = 8


def association_links(history, n_sources,
                      min_joint: int = MIN_JOINT,
                      threshold: float = UNION_THRESHOLD,
                      full_strength_at: int = FULL_STRENGTH_AT) -> Links:
    """Learn direct dependency links from verified history.

    Parameters
    ----------
    history:
        Iterable of ``(votes, label)`` pairs.  **One entry per independently
        verified target** — do not pass one entry per frame of the same
        target.
    n_sources:
        Number of sources; votes are indexed ``0 .. n_sources-1``.
    min_joint:
        Minimum number of shared errors before a link can be admitted.
    threshold:
        Minimum ``joint / union`` ratio.
    full_strength_at:
        Joint error count at which the strength reaches its maximum.

    Returns
    -------
    ``{(i, j): strength}`` with ``i < j`` and ``0 < strength <= 1``.
    """
    links: Links = {}
    for i, j in combinations(range(n_sources), 2):
        joint = union = 0
        for votes, label in history:
            vi, vj = votes[i], votes[j]
            if vi is None or vj is None:
                continue
            wrong_i = vi != label
            wrong_j = vj != label
            if wrong_i and wrong_j:
                joint += 1
            if wrong_i or wrong_j:
                union += 1
        if joint >= min_joint and union and joint / union >= threshold:
            links[(i, j)] = ((joint / union)
                             * min(1.0, joint / full_strength_at))
    return links


def direct_groups(members, links: Links, min_size: int = 2):
    """Group sources by *direct* links only (no transitive merging).

    If A–B and B–C are linked but A–C is not, then A and C must not be
    grouped together: they are not known to depend on each other, and grouping
    them would suppress innocent sources.

    Implementation: start with every member as its own group and merge two
    groups only when *every* cross-group pair has a link.  A plain
    connected-component (union-find) pass would merge A and C through B and
    would therefore treat two sources as dependent just because they share a
    neighbour.

    Parameters
    ----------
    members:
        Source indices to consider (typically the suspected colluders).
    links:
        Output of :func:`association_links`.
    min_size:
        Groups smaller than this are dropped (singletons are not groups).

    Returns
    -------
    List of sets, each a group of source indices.
    """
    members = list(members)
    groups = {m: {m} for m in members}
    owner = {m: m for m in members}

    for (i, j), strength in sorted(links.items(), key=lambda kv: -kv[1]):
        if not strength or i not in groups or j not in groups:
            continue
        left, right = groups[i], groups[j]
        if left is right:
            continue
        # Require a direct link between every cross-group pair.
        if not all((a, b) in links or (b, a) in links
                   for a in left for b in right):
            continue
        merged = left | right
        for a in merged:
            owner[a] = merged
            groups[a] = merged

    return [g for g in {id(v): v for v in groups.values()}.values()
            if len(g) >= min_size]
