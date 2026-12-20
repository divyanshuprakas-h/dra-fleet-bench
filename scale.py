"""Grow a dedicated synthetic fleet, then observe a burst of eight Pod bindings."""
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


def burst(size):
    _, _, claims, pods = objects("scale", (8, 8), False)
    requests, consumers = [], []
    for i in range(8):
        c,p = copy.deepcopy((claims[0],pods[0]))
        name=f"batch-{size}-{i}"
        c["metadata"]["name"]=p["metadata"]["name"]=name
        p["spec"]["resourceClaims"][0]["resourceClaimName"]=name
        p["metadata"]["labels"]["lab.example.com/batch"]=str(size)
        c["spec"]["devices"]["requests"][0]["exactly"]["count"]=1
        requests.append(c)
        consumers.append(p)
    return requests,consumers


def run():
    if not kubectl("config","current-context").decode().strip().startswith("kind-dra-lab-"):
        raise SystemExit("Use the disposable live.sh scale environment")
    create([x for x in json.loads(BASE)["items"] if x["kind"]=="DeviceClass"])
    start_index=0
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
        requests,pods=burst(size)
        create(requests)
        time.sleep(5)
        start=time.monotonic()
        create(pods)
        seen={}
        while len(seen)<len(pods):
            bound=get("pods","-l",f"lab.example.com/batch={size}")["items"]
            elapsed=time.monotonic()-start
            for pod in bound:
                if pod["spec"].get("nodeName"):
                    seen.setdefault(pod["metadata"]["name"],(pod["spec"]["nodeName"],elapsed))
            if elapsed>120:
                raise TimeoutError(f"Only {len(seen)} observed bindings")
            if len(seen)<len(pods):
                time.sleep(.1)
        for name,(node,observed) in sorted(seen.items()):
            dev,=get("resourceclaim",name)["status"]["allocation"]["devices"]["results"]
            key=(dev["driver"],dev["pool"],dev["device"])
            if (not node.startswith("scale-node-") or key[0]!="gpu.lab.example.com" or
                key[1]!=node or key[2] not in {f"gpu-{i}" for i in range(8)} or key in used):
                raise RuntimeError(f"Invalid allocation: {key}")
            used.add(key)
            print(f"{size},{name},{node},{key[2]},{observed:.5f}")
        report(f"{size} nodes / {size*8} devices: 8 bindings in {elapsed:.3f} s, {8/elapsed:.2f} observed bindings/s, {len(used)-8} prior claims")
        start_index=size

if __name__=="__main__":
    run()
