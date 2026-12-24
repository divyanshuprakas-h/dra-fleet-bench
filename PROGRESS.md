# Experiment log

## 24 December 2026

- Created 1,250 pools with eight device IDs each. Tested a nearly full inventory to catch accidental reuse of the same slot across nodes.
- Compared a driver-only request with a request pinned to slot seven. Recorded 9,000 timed calls in samples.csv. The last-slot selector increased median time at all three fleet sizes.
- Generated a 2,510-object gang fixture with four claims and four consumers. Checked object counts and claim references.
- Replayed 110 allocation cases across 22 layouts and five request widths. The CSV matched byte for byte. Compared the 20 seeded runs against the hypergeometric expectation.
- Repeated the latency benchmark for 18,000 observations across both passes. Checked six manifests containing 2,585 Kubernetes objects in total.
- Ran four placement cases on a disposable Kubernetes 1.37 cluster. Verified 32 unique device allocations and inspected the scheduler events for pending Pods.
- Checked the positive Kueue admission path and observed 24 Pod bindings on a separate cluster as it grew from 10 to 1,250 synthetic nodes.
- Added the [interactive explorer](explorer.html), [one-command offline checks](check.sh) and [live evidence](LIVE.md).
- Repeated the scale test for 48 total binding observations. Added a Kueue webhook readiness check after a transient failure on the second placement run.
