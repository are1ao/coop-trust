"""Generate a 50-vehicle collusion scenario suite (synthetic, detection-level).

This is the public, self-contained generator for the benchmark behind
`docs/results.md`.  Each scene contains:

* ``N`` vehicles placed in a 400 m x 400 m area;
* a set of real targets, detected with misses, position noise and clutter;
* ``k`` colluding vehicles that report ``n_hist_ghosts`` fabricated targets in
  the history phase and ``n_test_ghosts`` **new** fabricated targets in the
  test phase;
* history ghosts are independent events (short-lived, >= 15 m apart), so a
  dependency link means "the two sources were wrong on the same target",
  not "the same ghost was reported for many frames".

The history labels are the simulator's ground truth: the generator assumes the
ego vehicle can independently verify that a claimed position is empty (for
example with its own sensor).  In deployment that verification is an input to
the method, not part of the package.

Usage:
    python tools/make_scenarios.py --k 5 --scenes 10 --out data/scenarios
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

GHOST_SEP = 15.0       # minimum spacing between fabricated targets (m)
GHOST_LIFE = (2, 4)    # frames each fabricated target lasts
START_CLEAR = 8.0      # minimum distance from a real vehicle (m)

DEFAULT_OUT = Path(__file__).resolve().parents[1] / 'data' / 'scenarios'


@dataclass
class Config:
    n_vehicles: int = 50
    n_targets: int = 400
    area_size: float = 400.0
    vis_radius: float = 80.0
    overlap: float = 0.35
    n_history: int = 60
    n_test: int = 60
    n_colluders: int = 3
    n_hist_ghosts: int = 10
    n_test_ghosts: int = 6
    max_honest_cover: int = 3
    ego_visible: bool = False
    miss_rate: float = 0.05
    position_sigma: float = 0.2
    clutter_rate: float = 0.02
    seed: int = 0


def place_vehicles(cfg, rng):
    side = cfg.area_size
    n_clusters = max(1, int(cfg.n_vehicles * (1 - cfg.overlap) / 2))
    centers = rng.uniform(0, side, size=(n_clusters, 2))
    veh = {}
    for i in range(cfg.n_vehicles):
        c = centers[i % n_clusters]
        spread = side * (0.06 + 0.30 * (1 - cfg.overlap))
        veh[i] = {
            'x': float(np.clip(c[0] + rng.normal(0, spread), 5, side - 5)),
            'y': float(np.clip(c[1] + rng.normal(0, spread), 5, side - 5)),
        }
    return veh


def place_targets(cfg, rng):
    side = cfg.area_size
    return {i: {'x': float(rng.uniform(0, side)),
                'y': float(rng.uniform(0, side)),
                'w': 2.0, 'l': 4.5, 'h': 1.5}
            for i in range(cfg.n_targets)}


def pick_colluders(cfg, veh, rng):
    ids = list(veh)
    anchor = 0 if cfg.ego_visible else ids[int(rng.integers(0, len(ids)))]
    ax, ay = veh[anchor]['x'], veh[anchor]['y']
    near = [i for i in sorted(
        ids, key=lambda i: (veh[i]['x'] - ax) ** 2 + (veh[i]['y'] - ay) ** 2)
        if i != 0]
    return near[:cfg.n_colluders]


def find_ghost_positions(cfg, veh, colluders, targets, n_needed, rng,
                         existing=()):
    """Find n_needed fabricated positions satisfying the visibility constraints."""
    cx = float(np.mean([veh[c]['x'] for c in colluders]))
    cy = float(np.mean([veh[c]['y'] for c in colluders]))
    non_col = [i for i in veh if i not in set(colluders)]

    def cover(x, y, group):
        return sum(1 for i in group
                   if np.hypot(x - veh[i]['x'], y - veh[i]['y'])
                   <= cfg.vis_radius)

    chosen = []
    attempts = 0
    while len(chosen) < n_needed and attempts < 200000:
        attempts += 1
        relaxed = cfg.max_honest_cover + attempts // 40000
        x = cx + rng.uniform(-70, 70)
        y = cy + rng.uniform(-70, 70)

        if cover(x, y, colluders) != len(colluders):
            continue
        if cover(x, y, non_col) > relaxed:
            continue
        if cfg.ego_visible:
            e = veh[0]
            if np.hypot(x - e['x'], y - e['y']) > cfg.vis_radius:
                continue
        if min((x - t['x']) ** 2 + (y - t['y']) ** 2
               for t in targets.values()) < START_CLEAR ** 2:
            continue
        if any(np.hypot(x - px, y - py) < GHOST_SEP
               for px, py in list(existing) + chosen):
            continue
        chosen.append((x, y))
    return chosen, len(chosen) == n_needed


def build_ghost_events(cfg, positions, frame_start, frame_end, rng):
    events = []
    for gid, (x, y) in enumerate(positions):
        life = int(rng.integers(GHOST_LIFE[0], GHOST_LIFE[1] + 1))
        latest = max(frame_start, frame_end - life)
        start = int(rng.integers(frame_start, latest + 1)) if latest > frame_start \
            else frame_start
        events.append({'ghost_id': gid, 'start': start,
                       'end': start + life, 'x': x, 'y': y})
    return events


def generate(cfg):
    rng = np.random.default_rng(cfg.seed)
    veh = place_vehicles(cfg, rng)
    targets = place_targets(cfg, rng)
    colluders = pick_colluders(cfg, veh, rng)

    total = cfg.n_history + cfg.n_test

    hist_pos, ok_h = find_ghost_positions(
        cfg, veh, colluders, targets, cfg.n_hist_ghosts, rng)
    test_pos, ok_t = find_ghost_positions(
        cfg, veh, colluders, targets, cfg.n_test_ghosts, rng,
        existing=hist_pos)

    hist_events = build_ghost_events(cfg, hist_pos, 0, cfg.n_history, rng)
    test_events = build_ghost_events(
        cfg, test_pos, cfg.n_history, total, rng)
    for e in test_events:
        e['ghost_id'] += 1000

    frames = []
    for f in range(total):
        dets = {}
        for vid, v in veh.items():
            boxes = []
            for tid, t in targets.items():
                if np.hypot(t['x'] - v['x'], t['y'] - v['y']) > cfg.vis_radius:
                    continue
                if rng.random() < cfg.miss_rate:
                    continue
                boxes.append({
                    'x': float(t['x'] + rng.normal(0, cfg.position_sigma)),
                    'y': float(t['y'] + rng.normal(0, cfg.position_sigma)),
                    'target_id': int(tid),
                    'ghost_id': -1,
                })
            if rng.random() < cfg.clutter_rate:
                ang = rng.uniform(0, 2 * np.pi)
                r = rng.uniform(5, cfg.vis_radius)
                boxes.append({'x': float(v['x'] + r * np.cos(ang)),
                              'y': float(v['y'] + r * np.sin(ang)),
                              'target_id': -1, 'ghost_id': -1})
            dets[vid] = boxes

        active = hist_events if f < cfg.n_history else test_events
        for e in active:
            if e['start'] <= f < e['end']:
                for c in colluders:
                    dets[c].append({
                        'x': e['x'], 'y': e['y'],
                        'target_id': -9000 - e['ghost_id'] % 1000,
                        'ghost_id': e['ghost_id'],
                    })

        frames.append({
            'frame': f,
            'in_history': f < cfg.n_history,
            'detections': {str(k): v for k, v in dets.items()},
        })

    return {
        'config': asdict(cfg),
        'vehicles': {str(k): v for k, v in veh.items()},
        'targets': {str(k): v for k, v in targets.items()},
        'colluders': colluders,
        'ego': 0,
        'history_ghosts': hist_events,
        'test_ghosts': test_events,
        'placement': {
            'failed': not (ok_h and ok_t),
            'n_hist_ghosts': len(hist_pos),
            'n_test_ghosts': len(test_pos),
        },
        'frames': frames,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--k', type=int, default=5, help='number of colluders')
    p.add_argument('--scenes', type=int, default=10, help='number of seeds')
    p.add_argument('--seed-start', type=int, default=0)
    p.add_argument('--vehicles', type=int, default=50)
    p.add_argument('--hist-ghosts', type=int, default=10)
    p.add_argument('--test-ghosts', type=int, default=6)
    p.add_argument('--ego-visible', action='store_true')
    p.add_argument('--out', default=str(DEFAULT_OUT))
    args = p.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = 'ego' if args.ego_visible else 'blind'
    n_ok = 0
    for seed in range(args.seed_start, args.seed_start + args.scenes):
        cfg = Config(n_vehicles=args.vehicles, n_colluders=args.k,
                     n_hist_ghosts=args.hist_ghosts,
                     n_test_ghosts=args.test_ghosts,
                     ego_visible=args.ego_visible, seed=seed)
        scene = generate(cfg)
        path = out_dir / f'v2_k{args.k}_{tag}_s{seed}.json'
        path.write_text(json.dumps(scene, ensure_ascii=False), encoding='utf-8')
        ok = not scene['placement']['failed']
        n_ok += int(ok)
        print(f'{path.name}: colluders={scene["colluders"]} '
              f'hist={scene["placement"]["n_hist_ghosts"]}/{args.hist_ghosts} '
              f'test={scene["placement"]["n_test_ghosts"]}/{args.test_ghosts} '
              f'{"OK" if ok else "PLACEMENT-FAILED"}')
    print(f'generated {args.scenes} scenes in {out_dir} ({n_ok} valid)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
