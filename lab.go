package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	v "k8s.io/api/core/v1"
	r "k8s.io/api/resource/v1"
	m "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/util/sets"
	"k8s.io/dynamic-resource-allocation/cel"
	d "k8s.io/dynamic-resource-allocation/structured"
	"os"
	"time"
)

const driver = "gpu.lab.example.com"

type classes struct{ class *r.DeviceClass }

func (c classes) List() ([]*r.DeviceClass, error) { return []*r.DeviceClass{c.class}, nil }
func (c classes) Get(name string) (*r.DeviceClass, error) {
	if name != c.class.Name {
		return nil, fmt.Errorf("unknown class %q", name)
	}
	return c.class, nil
}
func selector(expr string) r.DeviceSelector {
	return r.DeviceSelector{CEL: &r.CELDeviceSelector{Expression: expr}}
}
func class() *r.DeviceClass {
	return &r.DeviceClass{TypeMeta: m.TypeMeta{Kind: "DeviceClass", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: "lab-gpu"}, Spec: r.DeviceClassSpec{Selectors: []r.DeviceSelector{selector("device.driver == '" + driver + "'")}}}
}
func slice(index int) *r.ResourceSlice {
	name := fmt.Sprintf("lab-node-%04d", index)
	s := &r.ResourceSlice{TypeMeta: m.TypeMeta{Kind: "ResourceSlice", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: name}, Spec: r.ResourceSliceSpec{Driver: driver, NodeName: &name, Pool: r.ResourcePool{Name: name, Generation: 1, ResourceSliceCount: 1}}}
	for i := 0; i < 8; i++ {
		id := fmt.Sprintf("gpu-%d", i)
		s.Spec.Devices = append(s.Spec.Devices, r.Device{Name: id, Attributes: map[r.QualifiedName]r.DeviceAttribute{"slot": {StringValue: &id}}})
	}
	return s
}
func claim(name string, count int64, slot string) *r.ResourceClaim {
	req := &r.ExactDeviceRequest{DeviceClassName: "lab-gpu", AllocationMode: r.DeviceAllocationModeExactCount, Count: count}
	if slot != "" {
		req.Selectors = []r.DeviceSelector{selector("device.attributes['" + driver + "'].slot == '" + slot + "'")}
	}
	c := &r.ResourceClaim{TypeMeta: m.TypeMeta{Kind: "ResourceClaim", APIVersion: "resource.k8s.io/v1"}, ObjectMeta: m.ObjectMeta{Name: name, Namespace: "default"}}
	c.Spec.Devices.Requests = []r.DeviceRequest{{Name: "gpu", Exactly: req}}
	return c
}
func must(err error) {
	if err != nil {
		panic(err)
	}
}
func allocate(slices []*r.ResourceSlice, index int, c *r.ResourceClaim, used sets.Set[d.DeviceID], cache *cel.Cache) []r.DeviceRequestAllocationResult {
	ctx := context.Background()
	a, err := d.NewAllocator(ctx, d.Features{DeviceTaints: true}, d.AllocatedState{AllocatedDevices: used}, classes{class()}, slices, cache)
	must(err)
	node := &v.Node{ObjectMeta: m.ObjectMeta{Name: *slices[index].Spec.NodeName}}
	result, err := a.Allocate(ctx, node, []*r.ResourceClaim{c})
	must(err)
	if len(result) == 0 {
		return nil
	}
	return result[0].Devices.Results
}
func emit(items []any) {
	must(json.NewEncoder(os.Stdout).Encode(map[string]any{"apiVersion": "v1", "kind": "List", "items": items}))
}
func fleet(n int) []*r.ResourceSlice {
	out := make([]*r.ResourceSlice, n)
	for i := range out {
		out[i] = slice(i)
	}
	return out
}
func export(n int) {
	items := []any{class()}
	for _, s := range fleet(n) {
		items = append(items, map[string]any{"apiVersion": "v1", "kind": "Node", "metadata": map[string]any{"name": s.Name, "annotations": map[string]string{"kwok.x-k8s.io/node": "fake"}, "labels": map[string]string{"type": "kwok", "kubernetes.io/hostname": s.Name}}, "status": map[string]any{"capacity": map[string]string{"cpu": "32", "memory": "128Gi", "pods": "110"}, "allocatable": map[string]string{"cpu": "32", "memory": "128Gi", "pods": "110"}}}, s)
	}
	items = append(items, claim("probe", 1, "gpu-7"), map[string]any{"apiVersion": "v1", "kind": "Pod", "metadata": map[string]string{"name": "probe", "namespace": "default"}, "spec": map[string]any{"nodeSelector": map[string]string{"type": "kwok"}, "tolerations": []any{map[string]string{"operator": "Exists"}}, "resourceClaims": []any{map[string]string{"name": "gpu", "resourceClaimName": "probe"}}, "containers": []any{map[string]any{"name": "probe", "image": "registry.k8s.io/pause:3.10", "resources": map[string]any{"claims": []any{map[string]string{"name": "gpu"}}}}}}})
	emit(items)
}
func main() {
	samples := flag.Int("samples", 100, "timed allocations per case")
	nodes := flag.Int("export", 0, "emit a KWOK fixture with this many nodes instead of measuring")
	flag.Parse()
	if *nodes < 0 || *nodes > 1250 || *samples < 1 {
		fmt.Fprintln(os.Stderr, "require 0..1250 nodes and positive samples")
		os.Exit(2)
	}
	if *nodes > 0 {
		export(*nodes)
		return
	}
	fmt.Println("nodes,devices,selector,trial,elapsed_ns")
	for _, n := range []int{10, 125, 1250} {
		ss := fleet(n)
		for _, slot := range []string{"", "gpu-7"} {
			label := slot
			if label == "" {
				label = "any"
			}
			c := claim("probe", 1, slot)
			cache := cel.NewCache(32, cel.Features{})
			used := sets.New[d.DeviceID]()
			for j := -10; j < *samples; j++ {
				i := (j + 10) % n
				start := time.Now()
				got := allocate(ss, i, c, used, cache)
				elapsed := time.Since(start)
				if len(got) != 1 || got[0].Pool != ss[i].Name || (slot != "" && got[0].Device != slot) {
					panic("unexpected allocation")
				}
				if j >= 0 {
					fmt.Printf("%d,%d,%s,%d,%d\n", n, n*8, label, j+1, elapsed.Nanoseconds())
				}
			}
		}
	}
}
