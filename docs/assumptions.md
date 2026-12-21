# Assumptions and known limits

This document states what the method relies on, and what it does not claim.
It is the most important file to read before trusting a number.

## 1. Dependency links require independently verified history

A link between two sources is learned only from events where **both** were
wrong at the same time:

```
joint >= MIN_JOINT (4)   and   joint / union >= 0.65
```

"Verified" means the truth of the event is known independently — an object
genuinely exists, or a claim about an empty position is confirmed empty.

**If no such events exist, no link is learned and the method degenerates to
ordinary weighted voting.** On the reference CARLA Town03 replay this was
exactly the case: no independently verifiable shared false report was found,
so the dependency graph stayed empty.

## 2. One event = one independently verified target, not one frame

This is a correctness requirement, not a preference.

A fabricated target observed over 60 frames is **one** event. Feeding each
frame as an event inflates `joint` from 1 to 60, crossing the `MIN_JOINT = 4`
threshold without any additional evidence, and the link it produces is not
evidence of dependence.

The reference dataset generator therefore produces **distinct ghost targets**
(each alive for a few frames, separated in space), and the evaluation counts
shared errors **per target**.

If you build your own history, enforce this — otherwise the dependency graph
will be spurious.

## 3. Silent-then-colluding attackers

If colluders behave honestly during history and begin reporting fabricated
objects only later, no shared errors were ever observed, no link is formed,
and the method gives no improvement over plain voting.

Measured on the reference dataset ("cold" mode): identical to plain voting.

## 4. History quality is assumed, then measured

The `confidence` module grades history quality from link strength and
verification rate, and downgrades or forces abstention when quality is low.
It is **not** a fix for bad history — it is a way to refuse to answer.

An earlier noise sweep (5% -> 23.9%, 20% -> 59.7%) was measured on the invalid
frame-counted history and is being re-derived; no noise numbers are claimed in
this release. See `docs/results.md`.

## 5. Attackers may reduce their exposure

If colluders only act in a fraction of history frames, the number of shared
errors shrinks linearly. The earlier exposure table (10% -> 41.3%,
5% -> 56.9%) came from the same invalid history and is being re-derived.

## 6. The physical-evidence module is an external input

`decide(..., physical=...)` takes `positive` / `negative` / `none` as
**given**. This package does not implement point-cloud verification: what
counts as a verified positive or negative is the integrator's responsibility.

## 7. Evaluation setting

The reported numbers come from a **detection-level simulation** on synthetic
50-vehicle scenes (`tools/make_scenarios.py`): vehicle positions are random in
a 400 m x 400 m area, detections have misses, position noise and clutter, and
the fabricating vehicles report an identical coordinates set with perfectly
synchronised detections. Earlier numbers on 288 CARLA Town03 layouts used the
invalid frame-counted history and are retracted; see `docs/results.md`.

## 8. What is not modelled

- Occlusion, field-of-view direction, sensor heterogeneity
- Communication loss, clock skew, message delay
- Attackers that report *moving* fabricated targets (the reference generators
  use independent, short-lived targets)
- Adaptive attackers who read the defence and shape their report history to
  avoid crossing the link threshold
