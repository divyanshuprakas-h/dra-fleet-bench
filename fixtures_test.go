package main

import (
	"encoding/json"
	"os"
	"testing"

	"k8s.io/apimachinery/pkg/util/validation/field"
	"k8s.io/kubernetes/pkg/api/legacyscheme"
	"k8s.io/kubernetes/pkg/apis/core"
	_ "k8s.io/kubernetes/pkg/apis/core/install"
	cv "k8s.io/kubernetes/pkg/apis/core/validation"
	"k8s.io/kubernetes/pkg/apis/resource"
	_ "k8s.io/kubernetes/pkg/apis/resource/install"
	rv "k8s.io/kubernetes/pkg/apis/resource/validation"
	"k8s.io/kubernetes/pkg/apis/scheduling"
	_ "k8s.io/kubernetes/pkg/apis/scheduling/install"
	sv "k8s.io/kubernetes/pkg/apis/scheduling/validation"
)

// Run through Kubernetes defaulting and built-in validation without a server.
// Admission plugins, CRDs and control-plane behavior require a live cluster.
func TestManifests(t *testing.T) {
	dec := legacyscheme.Codecs.UniversalDecoder()
	var list struct{ Items []json.RawMessage }
	data, err := os.ReadFile(os.Getenv("FIXTURE"))
	if err != nil {
		t.Fatal(err)
	}
	if err = json.Unmarshal(data, &list); err != nil || len(list.Items) == 0 {
		t.Fatal("empty or malformed fixture", err)
	}
	for i, item := range list.Items {
		obj, kind, err := dec.Decode(item, nil, nil)
		if err != nil {
			t.Fatal(i, err)
		}
		var issues field.ErrorList
		switch x := obj.(type) {
		case *core.Node:
			issues = cv.ValidateNode(x)
		case *core.Pod:
			issues = cv.ValidatePodCreate(x, cv.PodValidationOptions{})
		case *resource.DeviceClass:
			issues = rv.ValidateDeviceClass(x)
		case *resource.ResourceSlice:
			issues = rv.ValidateResourceSlice(x)
		case *resource.ResourceClaim:
			issues = rv.ValidateResourceClaim(x)
		case *scheduling.PodGroup:
			issues = sv.ValidatePodGroup(x)
		default:
			t.Fatalf("unexpected type %T", obj)
		}
		if len(issues) > 0 {
			t.Fatal(i, kind, issues)
		}
	}
	t.Logf("validated %d objects", len(list.Items))
}
