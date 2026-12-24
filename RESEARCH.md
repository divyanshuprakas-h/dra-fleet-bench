# Why 5,000 free GPUs may fit zero eight-GPU workers

NeoCloudCon Europe 2027 · DRA fleet bench · [Commit history, 5–24 December 2026](PROGRESS.md)

Research snapshot and measurements from 24 December 2026.

**Question.** Would you admit eight workers asking for eight GPUs each if the fleet reports 5,000 devices free? Look at the per-node distribution first. With eight slots per node a worker needs an entirely free node. In our controlled layouts, the number of workers that fit varied from zero to 625.

## Evidence

Each of 1,250 synthetic nodes owns eight exclusive devices. In every layout exactly 5,000 of the 10,000 device IDs are reserved. “Packed” puts all busy devices on 625 nodes. “Even” reserves four on each node. Each random layout samples exactly 5,000 busy IDs without replacement using a seeded Go permutation, seeds 42 through 61. These are synthetic stress cases, not a production trace.

| Devices per worker | Packed | Even | Random mean | Random range | Exact expected random mean |
|---:|---:|---:|---:|---:|---:|
| 1 | 5,000 | 5,000 | 5,000 | 5,000–5,000 | 5,000 |
| 2 | 2,500 | 2,500 | 2,187.85 | 2,165–2,209 | 2,187.500 |
| 4 | 1,250 | 1,250 | 801.60 | 785–815 | 800.836 |
| 5 | 625 | 0 | 451.80 | 425–470 | 454.033 |
| 8 | 625 | 0 | 4.75 | 0–9 | 4.869 |

Entries count successful, distinct, same-node claims in separate experiments. Only 3 of the 20 random layouts had room for eight eight-device claims. This is a descriptive count for these seeds. It cannot predict production admission rates. “Stranded” in the CSV means unusable at the tested width. Smaller requests may still fit.

**A useful counterexample.** With four-device requests, packed and even have identical total capacity. Even offers twice as many eligible nodes on the first request. Increasing the request by just one device drops even to zero. A free-device counter misses this transition, and a count of eligible nodes alone misses the second claim a fully free node can take.

## What we tested

The [upstream Kubernetes structured allocator](https://github.com/kubernetes/kubernetes/blob/765dd1d145814464051056c0eff14b7357eace82/staging/src/k8s.io/dynamic-resource-allocation/structured/allocator.go) evaluates a single candidate node. The harness reserves returned IDs in memory and checks each allocation until no further request fits. Each new width starts at the same original occupancy. A separate count checks every node against floor(free / width). Given interchangeable whole devices, no cross-node claims and no other constraints, the sum of these counts is exact. It is only an upper bound when further constraints apply.

For random occupancy let X be free slots on one node. The exact expected number of claims is 1,250 times the sum over x from 0 to 8 of floor(x / width) times C(5000,x) C(5000,8−x) / C(10000,8). This calculation uses linearity of expectation and does not assume independent nodes. See capacity.py.

The two 9,000-sample runs time allocator construction and a single candidate check with no occupied devices. They measure a different question. The original cluster.py requests gpu-7, so only one slot per node is eligible for those probes. Its 200 ms polling includes submission overhead. Do not use those timings as scheduler latency.

## Reproduce

Use Python 3.10+, Go 1.27.0 and a clean Kubernetes source checkout at the commit below. The Go launcher uses that tree's vendored packages. Run these commands from the extracted directory. No cluster is contacted.

```sh
export KUBE_SRC=/absolute/path/to/kubernetes
git -C "$KUBE_SRC" rev-parse HEAD
# Reference revision 765dd1d145814464051056c0eff14b7357eace82
sh fragmentation.sh > reproduced.csv
cmp fragmentation.csv reproduced.csv
python3 verify.py
python3 capacity.py
python3 placement.py even --gang > even-gang.json
```

The reference host was macOS arm64. The CSV includes all 110 cases. The three algorithmic controls are the one-device case, per-node capacity checks and ID uniqueness. The fixtures are structurally checked. See [live results](LIVE.md) for Pod binding and Kueue admission. Eviction and hardware performance were outside this study.

## The two-node control experiment

The live run used four isolated node pairs in one KWOK cluster. Enable GenericWorkload and scheduling.k8s.io/v1beta1. Verify PodGroup discovery, Node readiness, the two ResourceSlices and the scheduler's recognition of the group before interpreting results. placement.py exports two nodes with a total of 12 advertised devices, three Pods, three claims of four devices each and optionally one PodGroup with minCount 3. It removes the slot selector. This toy case varies advertised inventory to model residual capacity. It does not create competing background workloads.

| Arguments to placement.py | Free slots | Predicted bound Pods | Reason |
|---|---|---:|---|
| packed | 8 + 4 | 3 | Two fit on the first node and one on the second |
| packed --gang | 8 + 4 | 3 | The full group fits |
| even | 6 + 6 | 2 | Two slots on each node are left over |
| even --gang | 6 + 6 | 0 | The three-member minimum cannot fit |

The [live run](LIVE.md) confirmed all four predictions. Stage non-Pod objects first, wait for both Nodes to be Ready, then create the Pods. Record Pod UIDs, nodeName, claim allocations, PodGroup status and scheduling events for 180 seconds. Mark incomplete runs as censored. A timeout alone does not establish fragmentation. If the packed control fails, inspect API discovery, admission, feature gates, readiness and scheduler events before presenting the comparison. If the even gang binds partially, keep the trace and investigate group association, preemption and prior bindings. Do not equate assignment with application startup.

For latency, collect scheduler-side histograms separately from client-observed time to the last binding. Compare scheduler_scheduling_attempt_duration_seconds and scheduler_podgroup_scheduling_attempt_duration_seconds with sample counts and result labels. Keep versions, arrival rate, cluster size and claim shape fixed. Randomize run order and repeat runs. A four-Pod poll is unsuitable for tail latency.

**Kueue extension.** Test quota admission separately using a ResourceClaimTemplate, a mapped DeviceClass and a topology-aware flavor. In Kueue v0.20 compare KueueDRADeviceFeasibility off and on with its prerequisites. Inspect QuotaReserved, Admitted, draNoFit diagnostics and Pod bindings. The existing quota.yaml has no topologyName and cannot demonstrate that feature. A single-Pod feasibility check does not establish multi-Pod gang placement.

## Related work and talk structure

- [Weng et al., USENIX ATC 2023](https://www.usenix.org/system/files/atc23-weng.pdf) study fragmentation in GPU sharing. This exercise isolates whole-device placement through DRA. It introduces no new scheduling algorithm.
- [Kubernetes scheduler performance suite](https://github.com/kubernetes/kubernetes/tree/765dd1d145814464051056c0eff14b7357eace82/test/integration/scheduler_perf) separates resource publication and scheduling. Treat this harness as a small reproducible companion.
- [Kubernetes gang scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/gang-scheduling/) describes group minima and feature gates. [Scheduler metrics](https://kubernetes.io/docs/reference/instrumentation/metrics/) define the measurement boundaries.
- [Kueue v0.20 DRA](https://kueue.sigs.k8s.io/v0.20/docs/concepts/dynamic_resource_allocation/) explains topology-aware feasibility and its limits. [KWOK](https://kwok.sigs.k8s.io/docs/generated/kwok/) simulates API resource lifecycles.

**25-minute talk.** Ask the audience to vote on the 5,000-free question (2 min). Draw the two-node counterexample (4 min). Replay the allocator checks (6 min). Show where the four-to-five-device threshold appears and compare the random runs with the exact mean (5 min). Replay the live gang comparison and inspect the failed scheduling events (5 min). Close with measurement limitations and questions (3 min).
