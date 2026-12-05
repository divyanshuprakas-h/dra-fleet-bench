# DRA fleet bench

Benchmarking Kubernetes Dynamic Resource Allocation (DRA) across synthetic GPU fleets.

## Scope

- Measure structured DRA allocator latency across up to 1,250 nodes (10,000 devices).
- Study how GPU fragmentation affects multi-device requests.
- Verify pod binding, gang scheduling, and Kueue quota admission on KWOK clusters.
