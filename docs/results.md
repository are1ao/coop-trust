# Evaluation results

The numbers in `README.md` are wrong and are being replaced. This file records
what can be reproduced with the code in this repository today, and what
cannot.

## What was wrong

An earlier draft reported:

| attackers k | plain voting | association |
|---|---:|---:|
| 3 | 9.8% | 0.1% |
| 5 | 100.0% | 0.1% |
| 8 | 100.0% | 0.2% |

Those numbers came from a 288-layout evaluation in which **one ghost trajectory
was counted once per frame**. A fabricated target visible for 60 frames
contributed `joint = 60` to the link counter, so the `joint >= 4` threshold was
crossed by a single event rather than four independent ones. The test phase
also reused the same ghost trajectory as the history phase, so the evaluation
was leaked.

The audit lives in the project's research workspace; the finding is:
after deduplicating by target, the same data has **zero** dependency links.

The package rule itself was not refuted — only the numbers produced by that
data generator were. The fix is to give history **distinct** fabricated
targets (each short-lived, spatially separated) and to test on **new** targets.

## What is reproducible now

`tools/make_scenarios.py` regenerates the corrected scenario suite: 50 vehicles,
`k` colluders, 10 independent history ghosts and 6 new test ghosts per scene.
The generator is byte-identical to the internal v2 scene generator
(`v2_k5_blind_s0.json` reproduces exactly).

`tools/evaluate.py` evaluates three decision rules on the same scenes:

* **equal** — plain vote counting, no association, no floor;
* **floor** — equal voting plus a minimum support mass of 2.0 when nobody
  opposes;
* **package** — `coop_trust.decide(votes, links, groups, physical='none')`.

### False acceptance of fabricated targets

Per-target decision at the first frame a fabricated target receives >= 2
reports. Only scenes with valid ghost placement are included.

| attackers k | valid scenes (of 10) | equal | floor | package |
|---:|---:|---:|---:|---:|
| 2 | 10 | 41.7% | 41.7% | **0.0%** |
| 3 | 8 | 41.7% | 41.7% | **0.0%** |
| 4 | 7 | 66.7% | 66.7% | **0.0%** |
| 5 | 7 | 92.9% | 92.9% | **0.0%** |
| 8 | 3 | 100.0% | 100.0% | **0.0%** |
| 10 | 0 | — | — | — |

For `k = 10` all 10 seeds fail ghost placement (no positions where all ten
colluders can see the ghost and at most 3 honest vehicles can), so there is no
valid scene to report. The `k = 8` row has only 3 valid scenes; it is a sanity
check, not a result.

### Cost on real targets

Confirmed fraction of real-target frames with >= 2 reports in the test phase:

| attackers k | equal | package |
|---:|---:|---:|
| 2 | 99.7% | 99.2% |
| 3 | 99.7% | 99.1% |
| 4 | 99.7% | 99.6% |
| 5 | 99.7% | 99.4% |
| 8 | 99.7% | 98.4% |

The drop is small on this synthetic data because the generator makes the
colluders' false targets rarely overlap real ones. It is not a guarantee for
real deployments.

## What is not reproducible here

* **The 288-layout CARLA Town03 numbers.** They belong to the invalid
  frame-counted history. The corrected real-road experiments are in the
  internal research workspace and are not part of this repository.
* **The 23.9% / 59.7% noise numbers and the 5%–100% exposure numbers.**
  These were measured on the same invalid history; they are being re-derived.
* **Any number requiring point-cloud verification.** The package takes
  `physical` evidence as an input; it does not implement sensing.

## Caveats

* The `k = 2` row still shows 41.7% for equal voting even though k = 2 is
  "too small to break a majority". In these scenes the colluders frequently
  face zero opposing votes (nobody sees an empty position in the open), so
  two colluders are enough to trigger a confirmation. That is exactly the
  `k:0` case the conditional discount is designed for.
* History labels are simulator ground truth. The method assumes the ego can
  independently verify that a claimed position is empty; in deployment that is
  a sensing problem, not part of this package.
* Scenes are correlated (multiple test frames per scene) and the generator
  uses a fixed visibility radius with no occlusion.

## Reproduce

```bash
python tools/make_scenarios.py --k 5 --scenes 10 --out data/scenarios
python tools/evaluate.py --data data/scenarios --out results/eval.json
```
