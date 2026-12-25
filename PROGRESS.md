# DRA fleet bench progress

The [original history](https://github.com/divyanshuprakas-h/dra-fleet-bench/commits/ef622438bf62bdc93486409182370b7e62f3a40d/) lists 22 commits dated 5–24 December 2026. The dates below are Git metadata. The original [experiment results](RESULTS.md) and [live cluster runs](LIVE.md) were recorded on **24 December 2026**.

## Commit history · December 2026

| Git date | Commit | Change |
|---|---|---|
| 5 Dec | [5804800](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/580480024bb9ab63eda1d5f937f06448f5c50e90) | Project overview and initial setup |
| 6 Dec | [32d2a37](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/32d2a37d986dca9418928db3ae5c8b8b36edf09c) | Notes on how Kubernetes allocates devices |
| 7 Dec | [f4a49a7](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/f4a49a75e3f65f1eac57307ef3921b6d118d6f7d) | Local development setup |
| 8 Dec | [56c1b26](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/56c1b26b10f7fabcaefc60dfa6cf4995097c26c0) | Synthetic GPU inventory generator |
| 9 Dec | [81d96d7](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/81d96d72dfcca1317ccb747e03e7a7505fb77c06) | Device pools grouped by node |
| 10 Dec | [e35c47d](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/e35c47d171c07882bae96d4885bc6cfc62edfb22) | Kubernetes DRA allocator integration |
| 11 Dec | [5e4e73d](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/5e4e73d065d84a1e9ee342af6af4bfb424d8ef2a) | CEL selectors for device requests |
| 12 Dec | [5859861](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/58598612a7e33c4dbd51c585da3aee7d2d2cfebf) | Fleet configuration for 10,000 devices |
| 13 Dec | [1312967](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/13129679a7e3ac831463390440a1afbc5e2b7786) | Checks against reusing allocated devices |
| 14 Dec | [b11cbfb](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/b11cbfbf80187ed75b623d3ef7e94db7495f5b41) | CSV export for allocation timings |
| 15 Dec | [e9d7cdb](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/e9d7cdb13757a49378a313e165af106fb5f3c139) | Latency percentile comparison |
| 16 Dec | [c4113bf](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/c4113bf7af72e29bc4480a63bcd566732b4dc6df) | Packed, even and random occupancy patterns |
| 17 Dec | [4d5f470](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/4d5f470ee35d686b9a08c12a101cd6d93ae65791) | Tests for different device counts per request |
| 18 Dec | [b8e1cc3](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/b8e1cc327370a6ce0328bc24833aa3156290effd) | Capacity calculation for checking allocator results |
| 19 Dec | [e4f36fb](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/e4f36fb55b15b48c4fa97906659626dac32fffd7) | Disposable kind cluster with KWOK |
| 20 Dec | [f5049df](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/f5049df9ad1b4e4d74f094a548aa56c299f99344) | Timing harness for Pod bindings |
| 21 Dec | [611d0c5](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/611d0c575f468dcd93ef9f571fb29436f7b9f331) | Independent and gang scheduling comparison |
| 22 Dec | [9f484ea](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/9f484ea1bf08a739f386a6992bf5c0279fbd1fb4) | Kueue admission test |
| 23 Dec | [6b7a01b](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/6b7a01ba38916fc563d155382b38e9c07c2aa61b) | Webhook readiness check before queue creation |
| 24 Dec | [8ce8167](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/8ce8167e2a6f4175425a5c7a54c39238383a3017) | Interactive explorer and demo |
| 24 Dec | [50dc66f](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/50dc66f3005ac617aec3ba19dcdbdb3aaa455cb9) | Repeat measurements |
| 24 Dec | [ef62243](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/ef622438bf62bdc93486409182370b7e62f3a40d) | README and experiment summary |

## Experiment log · 24 December 2026

- Created 1,250 pools with eight device IDs each. Tested a nearly full inventory to catch accidental reuse of the same slot across nodes.
- Compared a driver-only request with a request pinned to slot seven. Recorded 9,000 timed calls in samples.csv. The last-slot selector increased median time at all three fleet sizes.
- Generated a 2,510-object gang fixture with four claims and four consumers. Checked object counts and claim references.
- Replayed 110 allocation cases across 22 layouts and five request widths. The CSV matched byte for byte. Compared the 20 seeded runs against the hypergeometric expectation.
- Repeated the latency benchmark for 18,000 observations across both passes. Checked six manifests containing 2,585 Kubernetes objects in total.
- Ran four placement cases on a disposable Kubernetes 1.37 cluster. Verified 32 unique device allocations and inspected the scheduler events for pending Pods.
- Checked the positive Kueue admission path and observed 24 Pod bindings on a separate cluster as it grew from 10 to 1,250 synthetic nodes.
- Added the [interactive explorer](explorer.html), [one-command offline checks](check.sh) and [live evidence](LIVE.md).
- Repeated the scale test for 48 total binding observations. Added a Kueue webhook readiness check after a transient failure on the second placement run.

The [first cluster run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623339918) passed. The [second run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415) reproduced the placement results but hit a Kueue webhook startup race. After adding a readiness probe, [both jobs passed](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51624936484).

## 25 December 2026

- [Tightened live checks](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/11420d4c676c8271cbd0dc45d90f4d91dcd6717b) after testing unrelated scheduling errors and stale Job references. Added repeated bursts and scheduler counter measurements.
- [Added offline CI](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/9cab1d07d2d0059e873b6cb0252bfba47f3fa5f5) against the original Kubernetes source revision. The local replay matched all 110 cases and passed the fixture and gang scheduling checks.
- Added [quota recovery, device taint and fabric controls](edges.py) and validated 20 additional Kubernetes objects. The expanded offline suite covers 2,605 objects and 23 Python tests.
- Published the [25-minute talk structure](TALK.md) and added live CI triggers for both the edge checks and scheduler metrics.
- [The first quota contention test](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51757763753) failed because the simulated Job finished before the next Job could wait. [Disabled automatic completion](https://github.com/divyanshuprakas-h/dra-fleet-bench/commit/355d444bc50465434a3725ed363fa1e29947c483) in the matrix cluster so the harness controls when quota becomes available.
- An [independent repeat](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51757999285) of the original setup passed all seven cases. The difference between the two attempts exposed the timing race. The [controlled run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51758549175) keeps the holder alive until deletion.
