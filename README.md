# DRA fleet bench

[![Live DRA lab](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/workflows/live.yml/badge.svg)](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/workflows/live.yml)

[![Offline DRA checks](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/workflows/offline.yml/badge.svg)](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/workflows/offline.yml)

**Can a fleet with 5,000 free GPUs fit one eight-GPU worker?** It depends on which nodes hold the free devices. On a synthetic fleet of 1,250 nodes, the Kubernetes DRA allocator fit 625 workers when the free devices were concentrated on empty nodes. It fit zero when each node had only four free slots.

![Two example node pairs with identical free capacity, showing 625 workers versus zero across the full fleet](placement.svg)

[25-minute talk structure](TALK.md) · [Results](RESULTS.md) · [Live cluster evidence](LIVE.md) · [Research notes](RESEARCH.md) · [36-second allocator demo](demo.mp4) · [GitHub Actions](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/workflows/live.yml)

**Version scope.** The offline allocator comes from Kubernetes development commit [765dd1d](https://github.com/kubernetes/kubernetes/commit/765dd1d145814464051056c0eff14b7357eace82) on the v1.38 alpha line. The live cluster runs v1.37.0. The two experiments answer different questions and cannot establish a performance difference between versions.

## What happened on a running cluster

With three Pods requesting four devices each, **8 + 4** free slots let all three bind. With **6 + 6**, two independent Pods bound, but a group requiring all three bound none. The scheduler reported that the minimum could not be met.

In the original [scale run](https://github.com/divyanshuprakas-h/dra-fleet-bench/actions/runs/51623843415/job/159566067164), Kubernetes bound eight Pods against 10,000 advertised devices. The client saw all eight by 0.520 seconds in the [first pass](bindings.csv) and 0.406 seconds in the [repeat](bindings-repeat.csv). These are observed batch times on simulated nodes.

The [expanded scale experiment](LIVE.md#repeated-bursts-and-scheduler-timing) verified [144 bindings](bursts.csv) across nine batches. At 10,000 devices the median time to observe all 16 bindings was **0.485 seconds** across three trials. It measures successful scheduling attempts separately from client observations.

The [quota, taint and fabric experiments](LIVE.md#quota-taints-and-fabric-placement) test three reasons why free devices may be unusable. In the [recorded cases](RESULTS.md#quota-and-device-controls), both waiting Jobs recovered without resubmission. The same four devices could satisfy a request across two fabric domains only when the matching constraint was removed. Run these checks with the matrix phase.

## Try it in a minute

Open [explorer.html](explorer.html), select **Download raw file**, and open the saved file in a browser. All 110 records are embedded. No install, network connection or GPU is needed after download.

1. Choose **4 devices**. Both the packed and even layouts fit 1,250 workers.
2. Switch to **5**. The even layout drops to zero. Each node still has four usable devices, but no worker can span nodes.
3. Choose **8** and change the seed. Only 3 of the 20 random layouts had space for eight such workers.
4. Scroll down and switch **8 + 4** to **6 + 6**. Compare the live placement counts and the two sets of Pod timestamps.

## What each experiment tells you

| Question | Evidence | Boundary |
|---|---|---|
| How many same-node requests fit? | [110 allocation cases](fragmentation.csv), checked against per-node arithmetic | Synthetic exclusive devices, no competing resource constraints |
| What does a selector cost? | [First run](samples.csv) and [repeat](repeat.csv), 18,000 timed allocator calls | One candidate at a time, no scheduler queue or network |
| Will Pods bind as a group? | [Two-node experiment](LIVE.md) with three four-device Pods per case | A binding does not prove that a GPU kernel ran |
| How does the fleet behave at scale? | [Eight-Pod bursts](scale.py) as the inventory grows | Client-observed wall time includes submission and polling |
| Did quota get reserved? | [Kueue probe](quota.yaml) checks admission, resource usage and node assignment | One eight-device Job, without topology-aware admission |

## Replay the offline tests

Use Python 3.10+ and the Go toolchain required by the [pinned Kubernetes source](https://github.com/kubernetes/kubernetes/tree/765dd1d145814464051056c0eff14b7357eace82). The reference host used Go 1.27.0 on macOS arm64. The launcher uses the upstream vendored dependencies. No kubeconfig is required.

```sh
git clone https://github.com/divyanshuprakas-h/dra-fleet-bench.git
cd dra-fleet-bench
git clone --filter=blob:none --no-checkout https://github.com/kubernetes/kubernetes.git ../kubernetes-lab
export KUBE_SRC="$(cd ../kubernetes-lab && pwd)"
git -C "$KUBE_SRC" checkout 765dd1d145814464051056c0eff14b7357eace82
sh check.sh
```

Already have that Kubernetes checkout? Set KUBE_SRC to its absolute path and run `sh check.sh`. The script replays the fragmentation matrix, compares the CSV byte for byte, checks API objects and runs the upstream gang scheduling unit tests. Machine-dependent timings are recorded separately.

```sh
sh run.sh -samples 1500 > fresh.csv
python3 report.py fresh.csv
python3 build_view.py
```

![Original run median and 95th percentile allocator latency in microseconds](latency.svg)

## Run the live lab

The [workflow](.github/workflows/live.yml) runs two independent jobs on disposable Linux runners. Fork the project and select **Actions → Live DRA lab → Run workflow**. For a local run, see [requirements, safety and interpretation](LIVE.md). Neither path requires physical GPUs.

The [original fixture generator](cluster.py) remains available for single-slot probes. Its default request targets gpu-7. The placement and scale jobs instead use [a checked-in fixture](template.json) generated by `python3 placement.py packed --gang`, with no slot filter. The offline suite checks that the export and template agree.

## Further reading

[Kubernetes DRA](https://kubernetes.io/docs/concepts/resource-management/dynamic-resource-allocation/) · [Gang scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/gang-scheduling/) · [KWOK](https://kwok.sigs.k8s.io/docs/user/kwok-in-cluster/) · [Kueue DRA](https://kueue.sigs.k8s.io/docs/concepts/dynamic_resource_allocation/) · [Experiment history](PROGRESS.md)

## Contributing and license

[How to reproduce a change](CONTRIBUTING.md) · [Apache License 2.0](LICENSE)
