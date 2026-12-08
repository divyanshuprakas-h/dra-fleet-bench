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

func main() {
	fmt.Println("generated slice:", slice(0).Name, "devices:", len(slice(0).Spec.Devices))
}
