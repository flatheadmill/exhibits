# Tantivy

The first room is the Occupied-range Sphere distance-walk explainer created
during the Tantivy source reading on 11 December 2026. It depicts the
experimental source retained at:

```text
/Users/alan/code/keep/projects/tantivy/sphere_distance_2026_12/final-review-2026-12-11/
```

The imported artifact came from:

```text
/Users/alan/code/keep/projects/tantivy/sphere_distance_2026_12/explainer-2026-12-11/
```

The public file remains self-contained and makes no network requests. Its
flat one-face simulation uses Euclidean distance, circles for caps, a Z-curve
for cell order, seven levels, and small edge budgets. It explains the control
flow and pruning decision; it is not a correctness or performance test of the
Rust implementation.

Run the simulation check with:

```sh
node notes/tantivy/test_sim.js
```

The test compares the illustrated walk with an all-pairs check over 1,260
generated scenes. It checks the illustration against itself, not the Rust
engine.
