"""Check actual scheduler bindings on disposable KWOK nodes. Run via live.sh."""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = (ROOT / "template.json").read_text()


def kubectl(*args, data=None):
    return subprocess.check_output(
        ["kubectl", "--request-timeout=60s", *args],
        input=json.dumps(data).encode() if data is not None else None,
    )


def get(kind, *args):
    return json.loads(kubectl("get", kind, *args, "-o", "json"))


def create(items):
    kubectl("create", "-f", "-", data={"kind": "List", "apiVersion": "v1", "items": items})


def objects(prefix, sizes, gang):
    # Disjoint node names, pools, claims and PodGroups avoid cleanup races.
    text = BASE.replace("lab-node-", prefix + "-node-").replace("probe-", prefix + "-probe-")
    text = text.replace("bench-group", prefix + "-group")
    items = json.loads(text)["items"]
    nodes = [x for x in items if x["kind"] == "Node"]
    slices = [x for x in items if x["kind"] == "ResourceSlice"]
    pods = [x for x in items if x["kind"] == "Pod"]
    claims = [x for x in items if x["kind"] == "ResourceClaim"]
    groups = [x for x in items if x["kind"] == "PodGroup"]
    devices = slices[0]["spec"]["devices"]
    for node, s, size in zip(nodes, slices, sizes):
        node["metadata"]["labels"]["lab.example.com/placement"] = prefix
        node["spec"] = {"taints": [{"key": "kwok.x-k8s.io/node", "value": "fake", "effect": "NoSchedule"}]}
        s["spec"]["devices"] = devices[:size]
    for pod in pods:
        pod["metadata"]["labels"]["lab.example.com/batch"] = prefix
        pod["spec"]["nodeSelector"]["lab.example.com/placement"] = prefix
        if not gang:
            pod["spec"].pop("schedulingGroup")
    return nodes, slices, claims + (groups if gang else []), pods


def ready(nodes):
    kubectl("wait", "--for=condition=Ready", "--timeout=120s",
            *["node/" + n["metadata"]["name"] for n in nodes])


def report(message):
    print(message, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
            print("- " + message, file=file)


def pending_signals(pod, events):
    uid = pod["metadata"]["uid"]
    messages = [e.get("message", "") for e in events
                if e.get("reason") == "FailedScheduling"
                and e.get("involvedObject", {}).get("uid") == uid]
    print(pod["metadata"]["name"], messages[-1:])
    signals = set()
    if any("2 cannot allocate all claims" in m for m in messages):
        signals.add("dra")
    if any("minCount (3) cannot be satisfied" in m for m in messages):
        signals.add("gang")
    return signals


def owned_by_probe(items, uid):
    return [item for item in items if any(
        owner.get("controller") is True and owner.get("kind") == "Job"
        and owner.get("name") == "lab-quota-probe" and owner.get("uid") == uid
        for owner in item["metadata"].get("ownerReferences", []))]


def matrix():
    cases = [("packed", (8, 4), False, 3), ("grouped", (8, 4), True, 3),
             ("even", (6, 6), False, 2), ("blocked", (6, 6), True, 0)]
    create([x for x in json.loads(BASE)["items"] if x["kind"] == "DeviceClass"])
    all_nodes, all_items, all_pods = [], [], []
    inventory = {}
    for prefix, sizes, gang, expected in cases:
        nodes, slices, claims, pods = objects(prefix, sizes, gang)
        all_nodes.extend(nodes)
        all_items.extend(slices + claims)
        all_pods.extend(pods)
        for s in slices:
            inventory[s["spec"]["nodeName"]] = {d["name"] for d in s["spec"]["devices"]}
    create(all_nodes)
    ready(all_nodes)
    create(all_items)
    start = time.monotonic()
    create(all_pods)
    last = None
    deadline = start + 180
    while True:
        observed = get("pods", "-l", "lab.example.com/batch")["items"]
        counts = {prefix: 0 for prefix, *_ in cases}
        for p in observed:
            prefix = p["metadata"]["labels"]["lab.example.com/batch"]
            if p["spec"].get("nodeName"):
                counts[prefix] += 1
        if counts != last:
            print(round(time.monotonic()-start, 2), counts, flush=True)
            last = counts
        if any(counts[k] > target for k, _, _, target in cases):
            raise RuntimeError("unexpected extra binding")
        if time.monotonic() >= deadline:
            break
        time.sleep(3)
    if len(observed) != 12:
        raise RuntimeError("missing Pods")
    evidence = {"even": set(), "blocked": set()}
    used = set()
    for pod in observed:
        spec = pod["spec"]
        name = pod["metadata"]["name"]
        prefix = pod["metadata"]["labels"]["lab.example.com/batch"]
        if prefix in ("grouped", "blocked") and spec.get("schedulingGroup", {}).get("podGroupName") != prefix+"-group":
            raise RuntimeError("group field dropped")
        node = spec.get("nodeName")
        if not node:
            events = get("events", "--field-selector", "involvedObject.name="+name)["items"]
            signals = pending_signals(pod, events)
            if prefix not in evidence or not signals or (prefix == "even" and "dra" not in signals):
                raise RuntimeError("missing expected scheduling failure for "+name)
            evidence[prefix].update(signals)
            continue
        results = get("resourceclaim", name)["status"]["allocation"]["devices"]["results"]
        if len(results) != 4 or not node.startswith(prefix+"-node-"):
            raise RuntimeError("incorrect binding")
        for item in results:
            key = (item["pool"], item["device"])
            if key in used or key[0] != node or key[1] not in inventory[node] or item["driver"] != "gpu.lab.example.com":
                raise RuntimeError("duplicate or invalid allocation")
            used.add(key)
    if "dra" not in evidence["even"] or evidence["blocked"] != {"dra", "gang"}:
        raise RuntimeError(f"incomplete scheduling evidence: {evidence}")
    report("Verified claim allocation failures in both fragmented cases and minCount in blocked")
    for key, shape, gang, target in cases:
        report(f"{key} {shape}, gang={gang}: {counts[key]}/3 bound after 180 s, expected {target}")
        if counts[key] != target:
            raise RuntimeError("binding count mismatch")
    report(f"{len(used)} unique device allocations verified")


def apply_quota():
    # Deployment availability can precede webhook endpoint propagation.
    # A dry run probes admission without partially creating the five objects.
    # Server-side apply also makes a transient failure during the real write safe to retry.
    for mode in (["--dry-run=server"], []):
        deadline = time.monotonic() + 90
        while True:
            result = subprocess.run(
                ["kubectl", "--request-timeout=30s", "apply", "--server-side", *mode,
                 "-f", str(ROOT / "quota.yaml")],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if result.returncode == 0:
                break
            transient = ("failed calling webhook" in result.stderr and
                         "kueue-webhook-service" in result.stderr)
            if not transient or time.monotonic() >= deadline:
                raise RuntimeError(result.stderr)
            print("Waiting for the Kueue admission webhook", flush=True)
            time.sleep(3)


def quota():
    nodes, slices, _, _ = objects("quota", (8, 4), False)
    node, s = nodes[0], slices[0]
    node["metadata"]["name"] = node["metadata"]["labels"]["kubernetes.io/hostname"] = "lab-node-0000"
    s["spec"]["pool"]["name"] = s["spec"]["nodeName"] = "lab-node-0000"
    create([node])
    ready([node])
    create([s])
    apply_quota()
    uid = get("job", "lab-quota-probe")["metadata"]["uid"]
    for _ in range(60):
        workloads = get("workloads.kueue.x-k8s.io")["items"]
        pods = get("pods","-l","job-name=lab-quota-probe")["items"]
        workloads = owned_by_probe(workloads, uid)
        pods = owned_by_probe(pods, uid)
        if len(workloads) == len(pods) == 1 and pods[0]["spec"].get("nodeName"):
            status = workloads[0].get("status", {})
            if any(c["type"]=="Admitted" and c["status"]=="True" for c in status.get("conditions", [])):
                usage = status["admission"]["podSetAssignments"][0]["resourceUsage"]
                if str(usage.get("example.com/gpu")) != "8" or pods[0]["spec"]["nodeName"] != "lab-node-0000":
                    raise RuntimeError(f"incorrect quota reservation {usage}")
                report("Kueue admitted eight devices and the Job Pod bound to lab-node-0000")
                return
        time.sleep(2)
    raise RuntimeError("Kueue admission and binding not observed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["matrix","quota"])
    args = parser.parse_args()
    if not kubectl("config","current-context").decode().strip().startswith("kind-dra-lab-"):
        raise SystemExit("Use live.sh to create an isolated cluster")
    {"matrix":matrix,"quota":quota}[args.phase]()
