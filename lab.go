package main

import (
	"fmt"
	r "k8s.io/api/resource/v1"
	m "k8s.io/apimachinery/pkg/apis/meta/v1"
)

const driver = "gpu.lab.example.com"

func slice(index int) *r.ResourceSlice {
	name := fmt.Sprintf("lab-node-%04d", index)
	s := &r.ResourceSlice{
		TypeMeta:   m.TypeMeta{Kind: "ResourceSlice", APIVersion: "resource.k8s.io/v1"},
		ObjectMeta: m.ObjectMeta{Name: name},
		Spec: r.ResourceSliceSpec{
			Driver:   driver,
			NodeName: &name,
			Pool:     r.ResourcePool{Name: name, Generation: 1, ResourceSliceCount: 1},
		},
	}
	for i := 0; i < 8; i++ {
		id := fmt.Sprintf("gpu-%d", i)
		s.Spec.Devices = append(s.Spec.Devices, r.Device{
			Name:       id,
			Attributes: map[r.QualifiedName]r.DeviceAttribute{"slot": {StringValue: &id}},
		})
	}
	return s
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
	fmt.Printf("generated %d node pools (%d devices)\n", len(ss), len(ss)*8)
}
