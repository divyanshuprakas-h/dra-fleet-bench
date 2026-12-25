# Live scheduler experiments

Original cluster runs on 24 December 2026 · [Commit history](PROGRESS.md)

GitHub-hosted Ubuntu runner · Kubernetes v1.37.0 · kind v0.33.0 · KWOK v0.8.0

The API server, scheduler and controllers ran in a disposable kind cluster.
KWOK simulated the worker nodes. ResourceSlices advertised synthetic whole devices.
The measurements cover control-plane decisions. They cannot tell us about
device initialization, GPU throughput, training performance or physical topology.

## Does splitting 12 devices change the result?

**Yes.** Each of the three Pods requested four devices from the same node. Only
the distribution of devices and group policy varied. Each case used its own
pair of nodes, names, pools, claims and selectors in the same cluster.
The harness submitted all 12 Pods, checked the group references survived API
admission and observed them for 180 seconds. Every bound claim used four
distinct advertised device IDs on its assigned node.

| Free slots | Policy | Expected bound | Observed bound | Pending |
|---|---|---:|---:|---:|
| 8 + 4 | Independent | 3 | 3 | 0 |
| 8 + 4 | Group minimum 3 | 3 | 3 | 0 |
| 6 + 6 | Independent | 2 | 2 | 1 |
| 6 + 6 | Group minimum 3 | 0 | 0 | 3 |

The first two independent workers in the even layout left two devices on
each node. Neither node could supply a third four-device request. Scheduler
events on the blocked group reported that minCount 3 could not be satisfied.
This distinguishes the capacity limit from a client-side timeout. Across all
cases the harness verified 32 distinct allocations.

[First placement log](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623339918/job/159564367262) · [Repeat job](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415/job/159566066711)

## Repeated bursts and scheduler timing

On 25 December 2026 the [scale job](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51755195465/job/159997182182) verified 144 distinct bindings across nine bursts. Each window recorded 16 successful scheduler attempts. [All nine summaries](bursts.csv) retain the precision printed by the workflow. The rate uses the unrounded elapsed time.

| Ready workers | Bound across 3 bursts | Median batch time (s) | Batch range (s) | Mean successful attempt by trial (ms) |
|---:|---:|---:|---:|---|
| 10 | 48 | 0.273 | 0.267–0.286 | 35.669, 42.167, 32.158 |
| 125 | 48 | 0.287 | 0.266–0.305 | 39.476, 47.964, 55.393 |
| 1250 | 48 | 0.485 | 0.458–0.560 | 51.663, 77.997, 68.531 |

The expanded [scale harness](scale.py) runs three bursts of 16 single-device Pods per fleet size. The same cluster grows from 10 to 125 to 1,250 simulated workers. Earlier allocations stay in place. The nine bursts start with 0, 16, 32, 48, 64, 80, 96, 112 and 128 reservations respectively. This design checks allocation uniqueness as the fleet grows. Inventory size, run order and occupancy vary together, so it cannot isolate the effect of node count.

- **Client time** starts before Pod creation and ends when polling first sees the whole batch bound. The job prints each Pod, node, device and observation time.
- **Scheduler time** uses the change in the Prometheus sum divided by the change in count for `scheduler_scheduling_attempt_duration_seconds` with `result="scheduled"`. The [reader](scheduler_metrics.py) uses a short-lived token with read access to /metrics on the disposable cluster. It samples over control-plane loopback before and after the batch. This mean includes all successful attempts during the window, potentially including system Pods. It cannot supply per-Pod timings or percentiles.

The placement job now requires a FailedScheduling event for each pending Pod UID. Both fragmented cases need evidence that neither eligible node can allocate the claims. The blocked group also needs a minCount failure. The Kueue check only accepts a Workload and Pod controlled by the current Job UID.

## Original eight-Pod bursts on a growing fleet

The [scale job](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415/job/159566067164) used a separate cluster. It grew the same inventory, kept earlier claims, waited for the target Ready count, created eight new claims and paused five seconds before each burst. The clock started before creating Pods and stopped at the first observation of the last binding. Every device ID was checked against the pool and previous allocations.

| Ready nodes | Devices | Prior claims | Bound | Elapsed | Observed bindings/s |
|---:|---:|---:|---:|---:|---:|
| 10 | 80 | 0 | 8 | 0.297 s | 26.97 |
| 125 | 1,000 | 8 | 8 | 0.268 s | 29.81 |
| 1,250 | 10,000 | 16 | 8 | 0.520 s | 15.39 |

[All 24 Pod observations](bindings.csv) come from the scale job above. At the largest size five bindings were visible at the first poll and the remaining three at the next. Repeated timestamps reflect a shared polling interval. These are client-observed times from one burst per size, including kubectl startup, creation, API requests and polling. They are not per-Pod scheduler latency or evidence of a scaling trend.

### Independent repeat

[Repeat log](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51624936484/job/159569773511) · [24 repeat observations](bindings-repeat.csv)

| Ready nodes | Devices | Prior claims | Bound | Elapsed | Observed bindings/s |
|---|---:|---:|---:|---:|---:|
| 10 | 80 | 0 | 8 | 0.204 s | 39.26 |
| 125 | 1,000 | 8 | 8 | 0.214 s | 37.43 |
| 1,250 | 10,000 | 16 | 8 | 0.406 s | 19.71 |

Both runs observed all 24 bindings. At 10,000 devices the last observation varied by 114 ms. Two bursts per size cannot separate scheduler costs from client and runner variability. The results support a functional claim that binding succeeded at this inventory size.

## Kueue admission

After the placement test, [the first run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623339918) installed Kueue v0.20.0 and mapped lab-gpu to example.com/gpu. The Job in [quota.yaml](quota.yaml) requested all eight devices on a new node. The test verified three separate conditions.

- The Kueue Workload reported Admitted=True.
- Its PodSet assignment reserved eight units of example.com/gpu.
- The Job Pod bound to lab-node-0000.

A [repeat](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415/job/159566066711) reproduced the placement counts, then failed while contacting the Kueue admission webhook immediately after rollout. The runner now probes admission with a server-side dry run. It retries transient webhook calls for up to 90 seconds per phase and fails immediately on a validation error. See the [corrected run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51624936484).

The original experiment covers successful admission. The pause container is a scheduling probe.

## Quota, taints and fabric placement

Run `bash live.sh matrix` on the disposable host described below. After the initial eight-device Job binds, [edges.py](edges.py) performs two quota transitions and five device placement checks. A pending Job is still eligible for reconsideration. These checks do not expect the API server to reject a valid Job.

| Experiment | What changes | Required evidence |
|---|---|---|
| Exhausted queue | Another Job holds all eight units. Delete that holder. | The waiting Job targets a separate eight-device node. Its Workload reports insufficient unused GPU quota. The same Job then reserves eight and binds. |
| Request above limit | Lower the queue limit to four before submitting an eight-device Job. Raise it to eight. | The Workload reports insufficient GPU quota. The original Job then reserves eight and binds. |
| Device maintenance | Mark one of four devices NoSchedule. Give only the second request a matching device toleration. | The first four-device claim remains unallocated. The second binds all four IDs. Both Pods have identical node tolerations. |
| Fabric locality | Require four devices sharing one fabric attribute. Compare a 2+2 split, four in one domain, and a split without the constraint. | Only the constrained split stays pending. Both controls must bind four distinct IDs on their selected node. |

**Why the lifecycle matters.** In the [first attempt](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51757763753/job/160005486792) KWOK completed the holder automatically. The next Job bound immediately, so the exhaustion assertion failed. The matrix phase now removes the pod-complete stage from its disposable cluster before creating Jobs. Readiness and deletion remain active. This lets the harness choose when the holder releases quota.

Each quota check requires a suspended Job with no owned Pod and a false QuotaReserved condition naming the GPU resource. Recovery must occur within 120 seconds of the intervention. Workload and Pod ownership are checked by Job UID.

Each device case has its own node and pool. The harness reads back the stored devices and claims, polls for at least 60 seconds and checks FailedScheduling events by Pod UID for both negative cases. An observation timeout alone cannot pass. The fabric attribute models a device group within one node. It does not measure physical interconnect speed or cross-node topology.

The limits and taints exist only in a disposable cluster. Do not run individual steps against a shared queue.

## Run it yourself

Use a disposable Linux host with Docker, kubectl compatible with Kubernetes 1.37,
kind v0.33.0, Python 3 and PyYAML. The setup pulls public images and release
manifests, creates a separate kubeconfig and deletes its own kind cluster on exit.
No existing cluster is needed. Run from the repository root.

```sh
bash live.sh matrix
bash live.sh scale
```

The matrix includes the Kueue probe. The scale job creates 1,250 Node and
1,250 ResourceSlice objects, so allow adequate CPU, memory, disk and time.
For hosted runs, see [the workflow](.github/workflows/live.yml). The two
jobs are independent. Expand **Check placement and admission** in the run
log for scheduler events, Pod names, device assignments and observations.

## Where to look if results differ

- Check that scheduling.k8s.io/v1beta1 is served and GenericWorkload is enabled. Inspect the stored Pod schedulingGroup and PodGroup minCount.
- Inspect Node readiness, selector labels, ResourceSlice node names and Pod events before interpreting a pending Pod. Compare the two packed controls first.
- Compare Workload admission and quota usage with the Job Pod's nodeName. A quota reservation alone does not demonstrate a binding.
- For timing comparisons, repeat on fresh clusters, vary run order and use scheduler metrics. A single eight-Pod burst cannot establish a latency distribution or a throughput ceiling.
