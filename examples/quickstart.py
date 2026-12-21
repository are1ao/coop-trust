"""Minimal end-to-end example: learn links, group sources, decide.

Runs without any dataset.  Shows the three-state outcome for a fabricated
object reported by three colluding vehicles against two denials.

    python examples/quickstart.py
"""

from coop_trust import (
    association_links, direct_groups, decide, explain, E_NONE,
)

N = 5


def main():
    # --- 1. History -----------------------------------------------------
    # One entry per independently verified target.  label 0 = verified empty.
    # Here the same five sources are repeatedly wrong in the same way.
    history = [((1, 1, 1, 0, 0), 0)] * 6

    # --- 2. Learn dependency structure ---------------------------------
    links = association_links(history, n_sources=N)
    print(f'links ({len(links)}):')
    for pair, strength in sorted(links.items()):
        print(f'  {pair}: {strength:.2f}')

    groups = direct_groups([0, 1, 2], links)
    print(f'groups: {groups}')

    # --- 3. Decide on a disputed object --------------------------------
    # Sources 0,1,2 report; sources 3,4 deny; ego cannot judge.
    votes = (1, 1, 1, 0, 0)
    verdict, info = decide(votes, links, groups, physical=E_NONE)

    label = {1: 'confirm', 0: 'reject', None: 'abstain'}
    print()
    print(f'verdict: {label[verdict]}  '
          f'(support {info["support"]:.2f} vs opposition {info["against"]:.0f})')
    print()
    print(explain(votes, links, groups, physical=E_NONE))

    # --- 4. Contrast: same votes, no dependency ------------------------
    verdict2, info2 = decide(votes, {}, [], physical=E_NONE)
    print()
    print(f'same votes, no links -> {label[verdict2]} '
          f'(support {info2["support"]:.2f})')


if __name__ == '__main__':
    main()
