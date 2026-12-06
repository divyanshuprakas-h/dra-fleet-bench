# DRA allocation notes

- `DeviceClass` defines the driver and base device selector.
- `ResourceSlice` publishes node-local device pools to the cluster.
- `ResourceClaim` requests a count of devices with optional CEL selectors.
- The structured allocator runs in-process inside `kube-scheduler` without calling a webhook.
