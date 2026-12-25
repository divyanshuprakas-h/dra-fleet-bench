# Experiment results

Original measurements from 24 December 2026 · [Experiment history](PROGRESS.md)

**25 December follow-up.** All 144 Pods bound across nine bursts on simulated nodes. The [trial log](bursts.csv) and [methodology](LIVE.md#repeated-bursts-and-scheduler-timing) separate client observation from scheduler timing. The eight-Pod results below use the original protocol.

**5,000 free devices supported anywhere from zero to 625 eight-device claims.**
The difference was how the free slots were distributed across 1,250 nodes.
Kubernetes' structured DRA allocator made the allocation decisions against synthetic inventory.
All 110 cases reproduced byte-for-byte. No physical GPUs were used.

[Research and assumptions](RESEARCH.md) · [All case data](fragmentation.csv) · [Initial timings](samples.csv) · [Repeat timings](repeat.csv)

## Live cluster results

[Corrected workflow and repeat](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51624936484) · [Repeat observations](bindings-repeat.csv)

[Live lab report](LIVE.md) · [Raw binding observations](bindings.csv) · [Placement and quota run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623339918) · [Scale run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415/job/159566067164)

| Experiment | Observation |
|---|---|
| 8 + 4 devices, independent / grouped | 3 / 3 Pods bound respectively |
| 6 + 6 devices, independent / grouped | 2 / 0 Pods bound respectively |
| 80, 1,000 and 10,000 synthetic devices | First pass 0.297, 0.268 and 0.520 s. Repeat 0.204, 0.214 and 0.406 s. Each burst included eight Pods. |
| Kueue | Eight quota units reserved and the Job Pod bound |

## Allocation latency

Each row summarizes 1,500 serial calls after 10 warmups. Times are in microseconds.
The timer includes allocator construction and one candidate node check. Both
requests match the driver. The slot request adds a CEL selector for gpu-7.
The same machine ran both passes. These are local measurements, unsuitable
for predicting Pod binding time or throughput.

| Run | Devices | Slot | p50 | p95 | p99 |
|---|---:|---|---:|---:|---:|
| Initial | 80 | any | 4.92 | 10.62 | 42.33 |
| Initial | 80 | gpu-7 | 23.00 | 71.25 | 130.08 |
| Initial | 1000 | any | 4.46 | 7.42 | 21.29 |
| Initial | 1000 | gpu-7 | 20.21 | 48.21 | 126.92 |
| Initial | 10000 | any | 16.75 | 23.29 | 33.58 |
| Initial | 10000 | gpu-7 | 34.12 | 44.08 | 157.58 |
| Repeat | 80 | any | 3.29 | 6.75 | 40.79 |
| Repeat | 80 | gpu-7 | 21.08 | 71.42 | 171.46 |
| Repeat | 1000 | any | 4.71 | 8.12 | 31.96 |
| Repeat | 1000 | gpu-7 | 22.00 | 57.88 | 148.38 |
| Repeat | 10000 | any | 17.54 | 23.71 | 38.08 |
| Repeat | 10000 | gpu-7 | 33.88 | 52.17 | 143.71 |

The slot filter increased median time at every size in both runs. At 10,000
devices the repeat medians were 17.54 and 33.88 µs. Tail timings varied.
The cases run in fixed order, so these two runs cannot establish a general scaling law.

## Fragmentation

All runs start with 5,000 free and 5,000 occupied devices. Counts are successful
same-node claims, with IDs reserved after each success. Each width starts fresh.
Random occupancy uses 20 permutations without replacement, seeds 42–61.

| Devices per claim | Packed | Even | Random mean | Range | Exact expected mean |
|---:|---:|---:|---:|---:|---:|
| 1 | 5,000 | 5,000 | 5,000 | 5,000–5,000 | 5,000 |
| 2 | 2,500 | 2,500 | 2,187.85 | 2,165–2,209 | 2,187.500 |
| 4 | 1,250 | 1,250 | 801.60 | 785–815 | 800.836 |
| 5 | 625 | 0 | 451.80 | 425–470 | 454.033 |
| 8 | 625 | 0 | 4.75 | 0–9 | 4.869 |

Three of 20 random layouts had room for eight eight-device claims. This is
a capacity check before scheduling. No PodGroup was bound in this experiment.
An independent arithmetic check caught an early mislabeled packed control.
That run was discarded, the control fixed, and the matrix rerun.

## Quota and device controls

[Run 7](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51757999285/job/160006261555) recorded all seven cases below. Both waiting Jobs kept the same UID through admission. Kueue withheld admission, leaving the Jobs suspended. No Pod existed for either Job while it waited.

| Case | Observed outcome |
|---|---|
| Eight units already reserved | Kueue reported eight more needed. After the holder was deleted, waiting-eight reserved eight and bound to reserve-node-0000. |
| Eight requested against a limit of four | Kueue reported maximum capacity four. After the limit rose to eight, over-limit reserved eight and bound to reserve-node-0001. |
| One of four devices tainted | The four-device request remained pending. |
| Same taint with a matching device toleration | All four IDs were allocated. |
| Two fabric domains with two devices each, matching required | The four-device request remained pending. |
| All four devices in one domain, matching required | All four IDs were allocated. |
| Two fabric domains with two devices each, matching disabled | All four IDs were allocated. |

The two negative placement cases had claim allocation failure events and no binding during the 60-second check. They show how a device rule can prevent placement even when the device count is sufficient. The fabric domains are synthetic device attributes on a single worker.

**Reproduction caveat.** [Run 6](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51757763753) failed when the simulated holder completed too early. Run 7 passed with the same lifecycle settings, exposing a timing dependency. [Run 8](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51758549175) uses explicit deletion to control release. See [the protocol](LIVE.md#quota-taints-and-fabric-placement).

## Verification record

| Check | Result |
|---|---|
| Fleet identity, occupied IDs, node locality, partial requests and resource API checks | Passed |
| 18,000 timing samples | All trial IDs present once per case, all durations positive |
| Deterministic replay | All 110 rows identical to fragmentation.csv |
| Four two-node fixtures | Claim references, widths, inventory and gang settings passed |
| Offline Kubernetes decoding, defaulting and validation | 2,605 objects across seven fixtures passed (2,510 + 29 + 11 + 12 + 11 + 12 + 20) |
| Observer tests with mocked kubectl | Bound, wrong-node and timeout cases passed |
| Invalid arguments | Zero nodes, excess workers, oversized fleet, zero samples and oversized export rejected |
| Upstream gang scheduling plugin unit tests and Go vet | Passed |
| Live KWOK binding, gang placement and Kueue admission | Passed on hosted runners. See [live results](LIVE.md). |

Offline validation covers built-in object validators. It excludes
admission webhooks and Kueue CRDs. The separate live run observed the predicted 3/3/2/0 binding counts and verified 32 unique allocations.

## Replay

Reference host: macOS arm64, Go 1.27.0, Python 3.14.7.
Set KUBE_SRC to [this Kubernetes revision](https://github.com/kubernetes/kubernetes/tree/765dd1d145814464051056c0eff14b7357eace82)
as described in [the setup guide](README.md). Run from the project root.

```sh
sh run.sh test
sh run.sh -samples 1500 > local.csv
python3 report.py local.csv
sh fragmentation.sh > reproduced.csv
cmp reproduced.csv fragmentation.csv
python3 verify.py
python3 capacity.py
python3 -m unittest -v test_cluster
sh check-fixtures.sh
(cd "$KUBE_SRC" && go test -count=1 ./pkg/scheduler/framework/plugins/gangscheduling)
```

## All 110 allocation cases

Eligible counts nodes that could fit at least one claim initially. Stranded
counts free devices left over at this width, which smaller requests may use.

| Layout | Width | Free | Eligible nodes | Claims placed | Stranded |
|---|---:|---:|---:|---:|---:|
| packed | 1 | 5000 | 625 | 5000 | 0 |
| packed | 2 | 5000 | 625 | 2500 | 0 |
| packed | 4 | 5000 | 625 | 1250 | 0 |
| packed | 5 | 5000 | 625 | 625 | 1875 |
| packed | 8 | 5000 | 625 | 625 | 0 |
| even | 1 | 5000 | 1250 | 5000 | 0 |
| even | 2 | 5000 | 1250 | 2500 | 0 |
| even | 4 | 5000 | 1250 | 1250 | 0 |
| even | 5 | 5000 | 0 | 0 | 5000 |
| even | 8 | 5000 | 0 | 0 | 5000 |
| random-42 | 1 | 5000 | 1242 | 5000 | 0 |
| random-42 | 2 | 5000 | 1203 | 2180 | 640 |
| random-42 | 4 | 5000 | 796 | 804 | 1784 |
| random-42 | 5 | 5000 | 447 | 447 | 2765 |
| random-42 | 8 | 5000 | 8 | 8 | 4936 |
| random-43 | 1 | 5000 | 1243 | 5000 | 0 |
| random-43 | 2 | 5000 | 1201 | 2190 | 620 |
| random-43 | 4 | 5000 | 806 | 811 | 1756 |
| random-43 | 5 | 5000 | 466 | 466 | 2670 |
| random-43 | 8 | 5000 | 5 | 5 | 4960 |
| random-44 | 1 | 5000 | 1245 | 5000 | 0 |
| random-44 | 2 | 5000 | 1206 | 2190 | 620 |
| random-44 | 4 | 5000 | 811 | 813 | 1748 |
| random-44 | 5 | 5000 | 439 | 439 | 2805 |
| random-44 | 8 | 5000 | 2 | 2 | 4984 |
| random-45 | 1 | 5000 | 1247 | 5000 | 0 |
| random-45 | 2 | 5000 | 1209 | 2189 | 622 |
| random-45 | 4 | 5000 | 796 | 801 | 1796 |
| random-45 | 5 | 5000 | 448 | 448 | 2760 |
| random-45 | 8 | 5000 | 5 | 5 | 4960 |
| random-46 | 1 | 5000 | 1240 | 5000 | 0 |
| random-46 | 2 | 5000 | 1202 | 2175 | 650 |
| random-46 | 4 | 5000 | 782 | 785 | 1860 |
| random-46 | 5 | 5000 | 464 | 464 | 2680 |
| random-46 | 8 | 5000 | 3 | 3 | 4976 |
| random-47 | 1 | 5000 | 1247 | 5000 | 0 |
| random-47 | 2 | 5000 | 1207 | 2202 | 596 |
| random-47 | 4 | 5000 | 810 | 813 | 1748 |
| random-47 | 5 | 5000 | 433 | 433 | 2835 |
| random-47 | 8 | 5000 | 3 | 3 | 4976 |
| random-48 | 1 | 5000 | 1243 | 5000 | 0 |
| random-48 | 2 | 5000 | 1207 | 2192 | 616 |
| random-48 | 4 | 5000 | 799 | 806 | 1776 |
| random-48 | 5 | 5000 | 449 | 449 | 2755 |
| random-48 | 8 | 5000 | 7 | 7 | 4944 |
| random-49 | 1 | 5000 | 1244 | 5000 | 0 |
| random-49 | 2 | 5000 | 1207 | 2209 | 582 |
| random-49 | 4 | 5000 | 796 | 802 | 1792 |
| random-49 | 5 | 5000 | 453 | 453 | 2735 |
| random-49 | 8 | 5000 | 6 | 6 | 4952 |
| random-50 | 1 | 5000 | 1249 | 5000 | 0 |
| random-50 | 2 | 5000 | 1211 | 2187 | 626 |
| random-50 | 4 | 5000 | 786 | 794 | 1824 |
| random-50 | 5 | 5000 | 445 | 445 | 2775 |
| random-50 | 8 | 5000 | 8 | 8 | 4936 |
| random-51 | 1 | 5000 | 1248 | 5000 | 0 |
| random-51 | 2 | 5000 | 1204 | 2190 | 620 |
| random-51 | 4 | 5000 | 798 | 805 | 1780 |
| random-51 | 5 | 5000 | 440 | 440 | 2800 |
| random-51 | 8 | 5000 | 7 | 7 | 4944 |
| random-52 | 1 | 5000 | 1243 | 5000 | 0 |
| random-52 | 2 | 5000 | 1203 | 2186 | 628 |
| random-52 | 4 | 5000 | 798 | 807 | 1772 |
| random-52 | 5 | 5000 | 458 | 458 | 2710 |
| random-52 | 8 | 5000 | 9 | 9 | 4928 |
| random-53 | 1 | 5000 | 1244 | 5000 | 0 |
| random-53 | 2 | 5000 | 1214 | 2184 | 632 |
| random-53 | 4 | 5000 | 781 | 786 | 1856 |
| random-53 | 5 | 5000 | 470 | 470 | 2650 |
| random-53 | 8 | 5000 | 5 | 5 | 4960 |
| random-54 | 1 | 5000 | 1246 | 5000 | 0 |
| random-54 | 2 | 5000 | 1210 | 2198 | 604 |
| random-54 | 4 | 5000 | 811 | 815 | 1740 |
| random-54 | 5 | 5000 | 460 | 460 | 2700 |
| random-54 | 8 | 5000 | 4 | 4 | 4968 |
| random-55 | 1 | 5000 | 1242 | 5000 | 0 |
| random-55 | 2 | 5000 | 1200 | 2204 | 592 |
| random-55 | 4 | 5000 | 802 | 805 | 1780 |
| random-55 | 5 | 5000 | 450 | 450 | 2750 |
| random-55 | 8 | 5000 | 3 | 3 | 4976 |
| random-56 | 1 | 5000 | 1247 | 5000 | 0 |
| random-56 | 2 | 5000 | 1205 | 2187 | 626 |
| random-56 | 4 | 5000 | 782 | 785 | 1860 |
| random-56 | 5 | 5000 | 470 | 470 | 2650 |
| random-56 | 8 | 5000 | 3 | 3 | 4976 |
| random-57 | 1 | 5000 | 1245 | 5000 | 0 |
| random-57 | 2 | 5000 | 1213 | 2173 | 654 |
| random-57 | 4 | 5000 | 791 | 791 | 1836 |
| random-57 | 5 | 5000 | 456 | 456 | 2720 |
| random-57 | 8 | 5000 | 0 | 0 | 5000 |
| random-58 | 1 | 5000 | 1244 | 5000 | 0 |
| random-58 | 2 | 5000 | 1201 | 2180 | 640 |
| random-58 | 4 | 5000 | 807 | 810 | 1760 |
| random-58 | 5 | 5000 | 457 | 457 | 2715 |
| random-58 | 8 | 5000 | 3 | 3 | 4976 |
| random-59 | 1 | 5000 | 1244 | 5000 | 0 |
| random-59 | 2 | 5000 | 1207 | 2165 | 670 |
| random-59 | 4 | 5000 | 787 | 790 | 1840 |
| random-59 | 5 | 5000 | 458 | 458 | 2710 |
| random-59 | 8 | 5000 | 3 | 3 | 4976 |
| random-60 | 1 | 5000 | 1245 | 5000 | 0 |
| random-60 | 2 | 5000 | 1205 | 2188 | 624 |
| random-60 | 4 | 5000 | 797 | 803 | 1788 |
| random-60 | 5 | 5000 | 425 | 425 | 2875 |
| random-60 | 8 | 5000 | 6 | 6 | 4952 |
| random-61 | 1 | 5000 | 1246 | 5000 | 0 |
| random-61 | 2 | 5000 | 1211 | 2188 | 624 |
| random-61 | 4 | 5000 | 801 | 806 | 1776 |
| random-61 | 5 | 5000 | 448 | 448 | 2760 |
| random-61 | 8 | 5000 | 5 | 5 | 4960 |
