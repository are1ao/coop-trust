# coop-trust

Trust assessment for cooperative perception (V2V) under **collusion attacks**.

Given per-source reports about a disputed object, the package estimates which
sources depend on each other from independently verified history, discounts
the vote mass of a dependency group that lacks independent support, and
returns a **three-state decision**: confirm / reject / abstain.

## The problem

In cooperative perception, vehicles share detected objects to see beyond their
own sensors. A compromised vehicle can fabricate objects. When several
vehicles **collude** and report the same fabricated object, the usual defence —
"many sources agree, so it is true" — fails by construction.

Most existing defences assume sources are **independent**. Collusion breaks
exactly that assumption. This package does not change how votes are counted;
it **estimates the dependency structure** and treats a dependent group as one
correlated unit.

## What it does not solve

- **Needs history with independent verification.** Links are learned from
  events where two sources were wrong at the same time. Without such events
  no link is formed and the method reduces to ordinary voting.
- **Silent-then-colluding attackers defeat it.** If colluders behave honestly
  during history, no link is formed. Measured on the reference dataset, this
  case gives no improvement over plain voting.
- **History quality matters.** The confidence module is intended to make the
  system abstain when history is untrustworthy. Earlier noise numbers
  (5% -> 23.9%) came from an invalid history construction and are being
  re-derived; see `docs/results.md`.
- **Events must be distinct targets.** Feeding many frames of one fabricated
  target as many events inflates the shared-error count and creates spurious
  links. See `docs/assumptions.md`.

## Install

```bash
pip install -e .
```

## Quick start

```python
from coop_trust import decide, association_links, direct_groups, E_NONE

# History: one entry per independently verified target
# (votes, label), label 1 = real object, 0 = verified empty
history = [((1, 1, 1, 0, 0), 0)] * 6

links  = association_links(history, n_sources=5)
groups = direct_groups([0, 1, 2], links)

# Current claim: sources 0,1,2 report; 3,4 deny; ego cannot judge
verdict, info = decide((1, 1, 1, 0, 0), links, groups, physical=E_NONE)
print(verdict, info['support'], info['against'])   # 0 1.0 2
```

`verdict` is `1` (confirm), `0` (reject) or `None` (abstain).

## Core concepts

| Concept | Meaning |
|---|---|
| **Event** | One independently verified target: `(votes, label)` |
| **Link** | `(i, j) -> strength`, learned from shared errors |
| **Group** | Sources joined only by *direct* links; no transitive merging |
| **Conditional discount** | Discount a group only when no independent source supports it |
| **Three-state decision** | Confirm / reject / abstain, with physical evidence taking priority |

## API

| Function | Purpose |
|---|---|
| `coop_trust.association_links(history, n_sources)` | Learn dependency links |
| `coop_trust.direct_groups(members, links)` | Group sources by direct links |
| `coop_trust.conditional_discount(votes, links, groups)` | Discounted support mass |
| `coop_trust.decide(votes, links, groups, physical=...)` | Three-state decision |
| `coop_trust.explain(...)` | Human-readable explanation |
| `coop_trust.estimate_quality(history, links)` | History-quality grade |
| `coop_trust.grade_verdict(verdict, grade)` | Adjust verdict by quality grade |

## Results

Simulated 50-vehicle scenes, false acceptance of fabricated targets (first
frame with >= 2 reports, valid-placement scenes only):

| attackers k | valid scenes | plain voting | this package |
|---:|---:|---:|---:|
| 2 | 10 | 41.7% | **0.0%** |
| 3 | 8 | 41.7% | **0.0%** |
| 4 | 7 | 66.7% | **0.0%** |
| 5 | 7 | 92.9% | **0.0%** |
| 8 | 3 | 100.0% | **0.0%** |

`k = 10` currently has no valid scene (ghost placement fails), so it is not
reported. Real-target confirmation drops by 0.1–1.3 percentage points
(99.7% -> 98.4–99.6%). Full tables, the retraction of the earlier 288-layout
numbers and the reproduce commands are in [docs/results.md](docs/results.md).

Reproduce:

```bash
pip install -e .
python tools/make_scenarios.py --k 5 --scenes 10 --out data/scenarios
python tools/evaluate.py --data data/scenarios --out results/eval.json
```

## License

Apache-2.0 — see [LICENSE](LICENSE).

## Citation

If you use this work, please cite the repository. A paper reference will be
added when available.
