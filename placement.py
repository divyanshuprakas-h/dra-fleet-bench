"""Render a two-node KWOK experiment without contacting a cluster."""
import argparse
import json
from cluster import fixture

def render(layout, gang):
    # Reuse the Pod generator for three consumers, retain just two node pools.
    data = fixture(3, 3, gang)
    data["items"] = [o for o in data["items"] if o["metadata"]["name"] != "lab-node-0002"]
    sizes = iter({"packed": (8, 4), "even": (6, 6)}[layout])
    for obj in data["items"]:
        spec = obj.get("spec", {})
        if obj["kind"] == "ResourceSlice":
            spec["devices"] = spec["devices"][:next(sizes)]
        elif obj["kind"] == "ResourceClaim":
            req = spec["devices"]["requests"][0]["exactly"]
            req.pop("selectors")
            req["count"] = 4
        elif obj["kind"] == "Pod":
            spec["nodeSelector"] = {"lab.example.com/placement": "yes"}
        elif obj["kind"] == "Node":
            obj["metadata"]["labels"]["lab.example.com/placement"] = "yes"
    return data

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=["packed","even"])
    parser.add_argument("--gang", action="store_true")
    args = parser.parse_args()
    print(json.dumps(render(args.layout, args.gang), indent=2))
