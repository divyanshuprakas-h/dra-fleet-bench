package main

import (
	"k8s.io/apimachinery/pkg/util/sets"
	"k8s.io/dynamic-resource-allocation/cel"
	d "k8s.io/dynamic-resource-allocation/structured"
	"testing"
)

func TestFleet(t *testing.T) {
	ss := fleet(1250)
	seen := sets.New[d.DeviceID]()
	for _, s := range ss {
		for _, dev := range s.Spec.Devices {
			seen.Insert(d.MakeDeviceID(driver, s.Spec.Pool.Name, dev.Name))
		}
	}
	if len(seen) != 10000 {
		t.Fatal(len(seen))
	}
	cache := cel.NewCache(8, cel.Features{})
	c := claim("target", 1, "gpu-7")
	if len(allocate(ss, 1249, c, seen, cache)) != 0 {
		t.Fatal("allocated an occupied device")
	}
	seen.Delete(d.MakeDeviceID(driver, ss[1249].Name, "gpu-7"))
	if len(allocate(ss, 0, c, seen, cache)) != 0 {
		t.Fatal("crossed node boundary")
	}
	got := allocate(ss, 1249, c, seen, cache)
	if len(got) != 1 || got[0].Device != "gpu-7" {
		t.Fatal(got)
	}
	if len(allocate(ss, 1249, claim("two", 2, ""), seen, cache)) != 0 {
		t.Fatal("partial allocation")
	}
}
