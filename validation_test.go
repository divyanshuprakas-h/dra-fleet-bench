package main

import (
	api "k8s.io/kubernetes/pkg/apis/resource"
	conv "k8s.io/kubernetes/pkg/apis/resource/v1"
	validate "k8s.io/kubernetes/pkg/apis/resource/validation"
	"testing"
)

func TestResourceAPI(t *testing.T) {
	var dc api.DeviceClass
	must(conv.Convert_v1_DeviceClass_To_resource_DeviceClass(class(), &dc, nil))
	if err := validate.ValidateDeviceClass(&dc); len(err) > 0 {
		t.Fatal(err)
	}
	var rs api.ResourceSlice
	must(conv.Convert_v1_ResourceSlice_To_resource_ResourceSlice(slice(0), &rs, nil))
	if err := validate.ValidateResourceSlice(&rs); len(err) > 0 {
		t.Fatal(err)
	}
	var rc api.ResourceClaim
	must(conv.Convert_v1_ResourceClaim_To_resource_ResourceClaim(claim("probe", 1, "gpu-7"), &rc, nil))
	if err := validate.ValidateResourceClaim(&rc); len(err) > 0 {
		t.Fatal(err)
	}
}
