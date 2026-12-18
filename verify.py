"""Independent arithmetic and structural checks for the research supplement."""
import csv
from statistics import mean
from placement import render

with open("fragmentation.csv") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 110
assert len({(r["layout"], r["width"]) for r in rows}) == 110
for r in rows:
    assert int(r["free_devices"]) == 5000
    assert int(r["width"])*int(r["placed_claims"])+int(r["stranded_devices"]) == 5000
for width in (1, 2, 4, 5, 8):
    fits = {r["layout"]:int(r["placed_claims"]) for r in rows if int(r["width"]) == width}
    assert fits["packed"] == 625*(8//width)
    assert fits["even"] == 1250*(4//width)
    sample = [fits[f"random-{i}"] for i in range(42,62)]
    print(width, fits["packed"], fits["even"], mean(sample), min(sample), max(sample))
for layout in ("packed","even"):
    for gang in (False,True):
        objects = render(layout,gang)["items"]
        def select(kind):
            return [x for x in objects if x["kind"] == kind]
        assert len(select("Node")) == len(select("ResourceSlice")) == 2
        sizes = [len(x["spec"]["devices"]) for x in select("ResourceSlice")]
        assert sum(sizes)==12 and sum(n//4 for n in sizes)==(3 if layout=="packed" else 2)
        claims = select("ResourceClaim")
        assert len(select("Pod")) == len(claims) == 3
        for p,c in zip(select("Pod"),claims):
            assert p["spec"]["resourceClaims"][0]["resourceClaimName"] == c["metadata"]["name"]
            req=c["spec"]["devices"]["requests"][0]["exactly"]
            assert req["count"]==4 and "selectors" not in req
            assert ("schedulingGroup" in p["spec"]) == gang
        assert len(select("PodGroup")) == int(gang)
        if gang:
            assert select("PodGroup")[0]["spec"]["schedulingPolicy"]["gang"]["minCount"]==3
print("All CSV and fixture checks passed")
