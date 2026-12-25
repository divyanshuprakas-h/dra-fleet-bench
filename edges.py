"""Additional DRA and Kueue checks for the disposable live.sh matrix cluster."""
import json
import time

from live import create, get, kubectl, objects, ready, report

DRIVER = "gpu.lab.example.com"
DOMAIN = DRIVER + "/fabric"
TAINT = "lab.example.com/maintenance"
RESOURCE = "example.com/gpu"


def device_case(case):
    nodes, slices, claims, pods = objects(case, (4, 4), False)
    node, resource, claim, pod = nodes[0], slices[0], claims[0], pods[0]
    devices = resource["spec"]["devices"]
    request = claim["spec"]["devices"]
    if case in ("tainted", "tolerated"):
        devices[0]["taints"] = [{"key": TAINT, "effect": "NoSchedule"}]
        if case == "tolerated":
            request["requests"][0]["exactly"]["tolerations"] = [
                {"key": TAINT, "operator": "Exists", "effect": "NoSchedule"}]
    elif case in ("split", "local", "unrestricted"):
        for i, device in enumerate(devices):
            domain = "a" if case == "local" or i < 2 else "b"
            device["attributes"][DOMAIN] = {"string": domain}
        if case != "unrestricted":
            request["constraints"] = [{"matchAttribute": DOMAIN}]
    else:
        raise ValueError(case)
    return node, resource, claim, pod


def device_checks():
    cases = {k: device_case(k) for k in
             ("tainted", "tolerated", "split", "local", "unrestricted")}
    nodes = [items[0] for items in cases.values()]
    create(nodes)
    ready(nodes)
    create([obj for _, resource, claim, _ in cases.values() for obj in (resource, claim)])
    for _, resource, claim, _ in cases.values():
        stored = get("resourceslice", resource["metadata"]["name"])["spec"]["devices"]
        for actual, expected in zip(stored, resource["spec"]["devices"], strict=True):
            assert_device(actual, expected)
        spec = get("resourceclaim", claim["metadata"]["name"])["spec"]["devices"]
        if spec != claim["spec"]["devices"]:
            raise RuntimeError(f"claim fields changed: {spec}")
    create([items[3] for items in cases.values()])
    deadline = time.monotonic() + 60
    evidence = set()
    while True:
        for case, (node, resource, claim, _) in cases.items():
            name = claim["metadata"]["name"]
            pod = get("pod", name)
            bound = pod["spec"].get("nodeName")
            allocation = get("resourceclaim", name).get("status", {}).get("allocation")
            if case in ("tainted", "split"):
                if bound or allocation:
                    raise RuntimeError(f"{case} unexpectedly allocated")
                if case not in evidence:
                    uid = pod["metadata"]["uid"]
                    events = get("events", "--field-selector", "involvedObject.uid="+uid)["items"]
                    if any(e.get("reason") == "FailedScheduling" and
                           "1 cannot allocate all claims" in e.get("message", "") for e in events):
                        evidence.add(case)
            elif bound:
                results = allocation["devices"]["results"]
                expected = {(DRIVER, bound, d["name"]) for d in resource["spec"]["devices"]}
                actual = {(d["driver"], d["pool"], d["device"]) for d in results}
                if bound != node["metadata"]["name"] or len(results) != 4 or actual != expected:
                    raise RuntimeError(f"{case} incorrect allocation: {results}")
                evidence.add(case)
            else:
                evidence.discard(case)
        if time.monotonic() >= deadline:
            break
        time.sleep(3)
    if evidence != set(cases):
        raise RuntimeError(f"missing evidence for {set(cases)-evidence}")
    report("Device taint: pending without a device toleration, four devices bound with it")
    report("Fabric: 2+2 constrained pending, 4+0 constrained and 2+2 unconstrained bound")


def assert_device(actual, expected):
    if actual["name"] != expected["name"] or actual["attributes"] != expected["attributes"]:
        raise RuntimeError(f"unexpected device attributes: {actual}")
    if expected.get("taints") and not any(t["key"] == TAINT and t["effect"] == "NoSchedule"
                                          for t in actual.get("taints", [])):
        raise RuntimeError("device taint dropped")


def children(kind, uid):
    return [x for x in get(kind)["items"] if any(
        r.get("controller") and r.get("kind") == "Job" and r.get("uid") == uid
        for r in x["metadata"].get("ownerReferences", []))]


def quota_evidence(status, pods, suspended, target, cause):
    conditions = {c["type"]: c for c in status.get("conditions", [])}
    admitted = conditions.get("Admitted", {}).get("status") == "True"
    if cause:
        if admitted or status.get("admission") or pods or not suspended:
            raise RuntimeError("Job escaped quota gate")
        condition = conditions.get("QuotaReserved", {})
        message = condition.get("message", "").lower()
        if condition.get("status") == "False" and cause + " for " + RESOURCE in message:
            return message
    elif admitted and len(pods) == 1 and pods[0]["spec"].get("nodeName"):
        admission = status["admission"]
        assignment, = admission["podSetAssignments"]
        if (admission["clusterQueue"] != "lab-eight" or suspended or
                str(assignment["resourceUsage"].get(RESOURCE)) != "8" or
                pods[0]["spec"]["nodeName"] != target):
            raise RuntimeError("incorrect recovered admission")
        return "admitted for eight devices and bound to " + target


def observe(name, uid, target, cause=None):
    deadline = time.monotonic() + 120
    status = {}
    while time.monotonic() < deadline:
        job = get("job", name)
        if job["metadata"]["uid"] != uid:
            raise RuntimeError("Job replaced")
        workloads = children("workloads.kueue.x-k8s.io", uid)
        if len(workloads) == 1:
            status = workloads[0].get("status", {})
            result = quota_evidence(status, children("pods", uid), job["spec"].get("suspend"), target, cause)
            if result:
                report(f"{name} ({uid}): {result}")
                return
        time.sleep(2)
    raise TimeoutError(f"{name}: {status}")


def quota_checks():
    import yaml
    from live import ROOT
    job = list(yaml.safe_load_all((ROOT / "quota.yaml").read_text()))[-1]
    nodes, slices, _, _ = objects("reserve", (8, 8), False)
    create(nodes)
    ready(nodes)
    create(slices)
    holder = "lab-quota-probe"
    for i, (name, cause) in enumerate([("waiting-eight", "insufficient unused quota"),
                                       ("over-limit", "insufficient quota")]):
        target = nodes[i]["metadata"]["name"]
        job["metadata"]["name"] = name
        job["spec"]["template"]["spec"]["nodeSelector"]["kubernetes.io/hostname"] = target
        if i:
            kubectl("delete", "job", holder, "--cascade=foreground", "--timeout=90s")
            set_quota(4)
        create([job])
        uid = get("job", name)["metadata"]["uid"]
        observe(name, uid, target, cause)
        if i:
            set_quota(8)
        else:
            kubectl("delete", "job", holder, "--cascade=foreground", "--timeout=90s")
        observe(name, uid, target)
        holder = name


def set_quota(amount):
    patch = [{"op": "replace", "path": "/spec/resourceGroups/0/flavors/0/resources/0/nominalQuota",
              "value": str(amount)}]
    kubectl("patch", "clusterqueue", "lab-eight", "--type=json", "-p", json.dumps(patch))


if __name__ == "__main__":
    if not kubectl("config", "current-context").decode().strip().startswith("kind-dra-lab-"):
        raise SystemExit("Run through live.sh matrix")
    quota_checks()
    device_checks()
