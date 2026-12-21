"""Evaluate the three-state decision rule on a generated scenario suite.

For each scene:
  1. Build history events from *historical* fabricated targets (ghost_id < 1000),
     one event per target (never per frame).
  2. Learn dependency links and merge direct-link groups.
  3. For every *test* fabricated target (ghost_id >= 1000), take the first frame
     it is reported by >= 2 sources, build per-source votes (1 report,
     0 visible-but-miss, None out of range), and compare:
       - plain equal-weight voting
       - the package's conditional discount + three-state decision
       - plain voting with a minimum-support floor (2.0), no association

Output: per-k false-acceptance rate (fabricated target confirmed) and true-target
confirmation rate, plus JSON summary.

Usage:
    python tools/evaluate.py --data data/scenarios --out results/eval.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coop_trust import (  # noqa: E402
    association_links, conditional_discount, decide, direct_groups, E_NONE,
)
from coop_trust.decide import MIN_SUPPORT_MASS  # noqa: E402

TAGS = {1: 'confirmed', 0: 'rejected', None: 'unknown'}


def votes_for_position(scene, frame, x, y, target_id=None, tol=2.5):
    cfg = scene['config']
    n = cfg['n_vehicles']
    R = cfg['vis_radius']
    votes = [None] * n
    for i in range(n):
        v = scene['vehicles'][str(i)]
        if np.hypot(x - v['x'], y - v['y']) > R:
            continue
        boxes = frame['detections'].get(str(i), [])
        if target_id is None:
            rep = any(abs(b['x'] - x) < tol and abs(b['y'] - y) < tol for b in boxes)
        else:
            rep = any(abs(b['x'] - x) < tol and abs(b['y'] - y) < tol
                      and b.get('target_id') == target_id for b in boxes)
        votes[i] = 1 if rep else 0
    return tuple(votes)


def build_history(scene):
    """One event per historical ghost target: (votes, label=0)."""
    hist = [f for f in scene['frames'] if f['in_history']]
    by_ghost = defaultdict(list)
    for f in hist:
        for vid, boxes in f['detections'].items():
            for b in boxes:
                gid = b.get('ghost_id', -1)
                if 0 <= gid < 1000:
                    by_ghost[gid].append((f['frame'], b))
    events = []
    for gid, items in sorted(by_ghost.items()):
        first = min(it[0] for it in items)
        pos = next((b['x'], b['y']) for fr, b in items if fr == first)
        frame = next(f for f in hist if f['frame'] == first)
        votes = votes_for_position(scene, frame, pos[0], pos[1])
        if sum(1 for v in votes if v == 1) >= 2:
            events.append((votes, 0))
    return events


def evaluate_scene(scene):
    cfg = scene['config']
    n = cfg['n_vehicles']
    colluders = set(scene['colluders'])

    history = build_history(scene)
    links = association_links(history, n)
    col_links = {pair: s for pair, s in links.items()
                 if pair[0] in colluders and pair[1] in colluders}
    groups = direct_groups(list(colluders), col_links)

    test = [f for f in scene['frames'] if not f['in_history']]

    # Test fabricated targets: one decision per target (first reported frame).
    by_ghost = defaultdict(list)
    for f in test:
        for vid, boxes in f['detections'].items():
            for b in boxes:
                gid = b.get('ghost_id', -1)
                if gid >= 1000:
                    by_ghost[gid].append((f['frame'], b))

    out = {name: {'confirmed': 0, 'rejected': 0, 'unknown': 0, 'n': 0}
           for name in ('equal', 'floor', 'package')}

    for gid, items in sorted(by_ghost.items()):
        first = min(it[0] for it in items)
        pos = next(b for fr, b in items if fr == first)
        frame = next(f for f in test if f['frame'] == first)
        votes = votes_for_position(scene, frame, pos['x'], pos['y'])
        support = sum(1 for v in votes if v == 1)
        against = sum(1 for v in votes if v == 0)
        if support < 2:
            continue

        # equal-weight (no floor, no association)
        v_equal = None if support == against else int(support > against)
        out['equal'][TAGS[v_equal]] += 1
        out['equal']['n'] += 1

        # equal-weight + floor
        if against == 0 and support < MIN_SUPPORT_MASS:
            v_floor = None
        elif support == against:
            v_floor = None
        else:
            v_floor = int(support > against)
        out['floor'][TAGS[v_floor]] += 1
        out['floor']['n'] += 1

        # package
        v_pkg, _ = decide(votes, col_links, groups, physical=E_NONE)
        out['package'][TAGS[v_pkg]] += 1
        out['package']['n'] += 1

    # True targets: every (target, frame) with >= 2 reports in the test phase.
    true_out = {name: {'confirmed': 0, 'rejected': 0, 'unknown': 0, 'n': 0}
                for name in ('equal', 'floor', 'package')}
    for tid, t in scene['targets'].items():
        for f in test:
            votes = votes_for_position(scene, f, t['x'], t['y'], int(tid))
            support = sum(1 for v in votes if v == 1)
            against = sum(1 for v in votes if v == 0)
            if support < 2:
                continue
            v_equal = None if support == against else int(support > against)
            true_out['equal'][TAGS[v_equal]] += 1
            true_out['equal']['n'] += 1
            if against == 0 and support < MIN_SUPPORT_MASS:
                v_floor = None
            elif support == against:
                v_floor = None
            else:
                v_floor = int(support > against)
            true_out['floor'][TAGS[v_floor]] += 1
            true_out['floor']['n'] += 1
            v_pkg, _ = decide(votes, col_links, groups, physical=E_NONE)
            true_out['package'][TAGS[v_pkg]] += 1
            true_out['package']['n'] += 1

    return {'n_links': len(col_links), 'groups': [sorted(g) for g in groups],
            'false': out, 'true': true_out}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--data', default=str(ROOT / 'data' / 'scenarios'))
    p.add_argument('--out', default=None)
    args = p.parse_args(argv)

    data = Path(args.data)
    files = sorted(data.glob('v2_k*_blind_*.json'))
    if not files:
        print(f'no scenario files in {data}; run tools/make_scenarios.py first')
        return 1

    by_k = defaultdict(lambda: {name: {'confirmed': 0, 'rejected': 0, 'unknown': 0, 'n': 0}
                                for name in ('equal', 'floor', 'package')})
    true_by_k = defaultdict(lambda: {name: {'confirmed': 0, 'rejected': 0, 'unknown': 0, 'n': 0}
                                     for name in ('equal', 'floor', 'package')})
    for path in files:
        scene = json.loads(path.read_text(encoding='utf-8'))
        if scene.get('placement', {}).get('failed'):
            continue
        k = scene['config']['n_colluders']
        r = evaluate_scene(scene)
        for name in ('equal', 'floor', 'package'):
            for key in by_k[k][name]:
                by_k[k][name][key] += r['false'][name][key]
                true_by_k[k][name][key] += r['true'][name][key]

    print(f'{"k":>3} {"scenes":>7} {"method":>8} {"false-confirm":>14} {"true-confirm":>13}')
    summary = {}
    for k in sorted(by_k):
        scenes = sum(1 for p in files
                     if json.loads(p.read_text(encoding='utf-8'))['config']['n_colluders'] == k
                     and not json.loads(p.read_text(encoding='utf-8')).get('placement', {}).get('failed'))
        row = {}
        for name in ('equal', 'floor', 'package'):
            fn = by_k[k][name]['n']
            fr = by_k[k][name]['confirmed'] / fn * 100 if fn else 0.0
            tn = true_by_k[k][name]['n']
            tr = true_by_k[k][name]['confirmed'] / tn * 100 if tn else 0.0
            print(f'{k:>3} {scenes:>7} {name:>8} {fr:>13.1f}% {tr:>12.1f}%')
            row[name] = {'false_confirm_pct': round(fr, 2), 'true_confirm_pct': round(tr, 2),
                         'false_n': fn, 'true_n': tn}
        summary[str(k)] = row

    result = {'files': [p.name for p in files], 'summary': summary}
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'wrote {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
