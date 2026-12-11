package main

import (
	"context"
	"fmt"
	v "k8s.io/api/core/v1"
	r "k8s.io/api/resource/v1"
	m "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/util/sets"
	"k8s.io/dynamic-resource-allocation/cel"
	d "k8s.io/dynamic-resource-allocation/structured"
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
func fleet(n int) []*r.ResourceSlice {
	out := make([]*r.ResourceSlice, n)
	for i := range out {
		out[i] = slice(i)
	}
	return out
}
func main() {
	ss := fleet(10)
	got := allocate(ss, 0, claim("probe", 1, "gpu-7"), sets.New[d.DeviceID](), cel.NewCache(32, cel.Features{}))
	fmt.Println("allocated:", got[0].Pool, got[0].Device)
}
