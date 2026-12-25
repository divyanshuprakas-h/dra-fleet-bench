"""Grow a dedicated synthetic fleet, then observe three bursts of sixteen bindings at each size."""
from scheduler_metrics import reader, describe
import copy
import json
import time
from concurrent.futures import ThreadPoolExecutor
from live import BASE, create, get, kubectl, objects, report


def inventory(start, end):
    nodes, slices, _, _ = objects("scale", (8, 8), False)
    for i in range(start,end):
        node, resource = copy.deepcopy((nodes[0], slices[0]))
        name = f"scale-node-{i:04d}"
        node["metadata"]["name"] = node["metadata"]["labels"]["kubernetes.io/hostname"] = name
        resource["metadata"]["name"] = resource["spec"]["nodeName"] = resource["spec"]["pool"]["name"] = name
        yield node,resource


def burst(size, trial):
    _, _, claims, pods = objects("scale", (8, 8), False)
    requests, consumers = [], []
    for i in range(16):
        c,p = copy.deepcopy((claims[0],pods[0]))
        name=f"batch-{size}-{trial}-{i}"
        c["metadata"]["name"]=p["metadata"]["name"]=name
        p["spec"]["resourceClaims"][0]["resourceClaimName"]=name
        p["metadata"]["labels"]["lab.example.com/batch"]=f"{size}-{trial}"
        c["spec"]["devices"]["requests"][0]["exactly"]["count"]=1
        requests.append(c)
        consumers.append(p)
    return requests,consumers


def run():
    if not kubectl("config","current-context").decode().strip().startswith("kind-dra-lab-"):
        raise SystemExit("Use the disposable live.sh scale environment")
    create([x for x in json.loads(BASE)["items"] if x["kind"]=="DeviceClass"])
    start_index=0
    sample = reader()
    used=set()
    for size in (10,125,1250):
        batch = [item for pair in inventory(start_index,size) for item in pair]
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(create,[batch[i:i+50] for i in range(0,len(batch),50)]))
        deadline=time.monotonic()+210
        while True:
            nodes=get("nodes","-l","lab.example.com/placement=scale")["items"]
            healthy=sum(any(c["type"]=="Ready" and c["status"]=="True"
                            for c in n["status"].get("conditions",[])) for n in nodes)
            if healthy==size:
                break
            if time.monotonic()>deadline:
                raise TimeoutError(f"Ready nodes: {healthy}/{size}")
            time.sleep(4)
        print(f"Ready: {size} nodes, {8*size} devices",flush=True)
        for trial in range(1, 4):
            requests,pods=burst(size, trial)
            create(requests)
            time.sleep(5)
            before = sample()
            start=time.monotonic()
            create(pods)
            seen={}
            while len(seen)<len(pods):
                bound=get("pods","-l",f"lab.example.com/batch={size}-{trial}")["items"]
                elapsed=time.monotonic()-start
                for pod in bound:
                    if pod["spec"].get("nodeName"):
                        seen.setdefault(pod["metadata"]["name"],(pod["spec"]["nodeName"],elapsed))
                if elapsed>120:
                    raise TimeoutError(f"Only {len(seen)} observed bindings")
                if len(seen)<len(pods):
                    time.sleep(.1)
            after = sample()
            if set(seen) != {p["metadata"]["name"] for p in pods}:
                raise RuntimeError("unexpected Pod identities")
            claims = {c["metadata"]["name"]: c for c in get("resourceclaims")["items"]}
            for name,(node,observed) in sorted(seen.items()):
                dev,=claims[name]["status"]["allocation"]["devices"]["results"]
                key=(dev["driver"],dev["pool"],dev["device"])
                if (not node.startswith("scale-node-") or key[0]!="gpu.lab.example.com" or
                    key[1]!=node or key[2] not in {f"gpu-{i}" for i in range(8)} or key in used):
                    raise RuntimeError(f"Invalid allocation: {key}")
                used.add(key)
                print(f"{size},{name},{node},{key[2]},{observed:.5f}")
            report(f"{size} nodes / {size*8} devices, trial {trial}: 16 bindings in {elapsed:.3f} s, {16/elapsed:.2f} observed bindings/s, {len(used)-16} prior claims")
            describe(before, after)
        start_index=size

if __name__=="__main__":
    run()
