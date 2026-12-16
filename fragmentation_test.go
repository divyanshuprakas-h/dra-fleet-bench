package main

import (
	"encoding/csv"
	"fmt"
	"math/rand"
	"os"
	"strconv"
	"testing"

	"k8s.io/apimachinery/pkg/util/sets"
	"k8s.io/dynamic-resource-allocation/cel"
	d "k8s.io/dynamic-resource-allocation/structured"
)

// TestFragmentation checks every fit against an independent per-node count.
// Every width starts from the same snapshot. Each successful allocation
// reserves the returned IDs before the next request on that node.
func TestFragmentation(t *testing.T) {
	const nodes = 1250
	ss := fleet(nodes)
	cache := cel.NewCache(32, cel.Features{})
	var w *csv.Writer
	if path := os.Getenv("FIT_CSV"); path != "" {
		f, err := os.Create(path)
		if err != nil {
			t.Fatal(err)
		}
		defer f.Close()
		w = csv.NewWriter(f)
		must(w.Write([]string{"layout", "width", "free_devices", "eligible_nodes", "placed_claims", "stranded_devices"}))
	}
	for seed := 40; seed <= 61; seed++ {
		layout := fmt.Sprintf("random-%d", seed)
		if seed == 40 {
			layout = "packed"
		} else if seed == 41 {
			layout = "even"
		}
		occupied := sets.New[d.DeviceID]()
		free := make([]int, nodes)
		perm := rand.New(rand.NewSource(int64(seed))).Perm(nodes * 8)
		for i, s := range ss {
			for j, dev := range s.Spec.Devices {
				var busy bool
				switch layout {
				case "even":
					busy = j < 4
				case "packed":
					busy = i < nodes/2
				default:
					busy = perm[8*i+j] < nodes*4
				}
				if busy {
					occupied.Insert(d.MakeDeviceID(driver, s.Name, dev.Name))
				} else {
					free[i]++
				}
			}
		}
		if len(occupied) != 5000 {
			t.Fatal("wrong occupancy")
		}
		for _, width := range []int{1, 2, 4, 5, 8} {
			used := occupied.Clone()
			c := claim("worker", int64(width), "")
			eligible, placed := 0, 0
			for i, s := range ss {
				for k := 0; ; k++ {
					got := allocate(ss, i, c, used, cache)
					if k == free[i]/width {
						if len(got) != 0 {
							t.Fatalf("excess allocation on %s", s.Name)
						}
						break
					}
					if len(got) != width {
						t.Fatalf("%s, width %d, node %d: got %d", layout, width, i, len(got))
					}
					for _, dev := range got {
						id := d.MakeDeviceID(dev.Driver, dev.Pool, dev.Device)
						if dev.Driver != driver || dev.Pool != s.Name || used.Has(id) {
							t.Fatalf("invalid or reused device %v", id)
						}
						used.Insert(id)
					}
					if k == 0 {
						eligible++
					}
					placed++
				}
			}
			stranded := nodes*8 - len(used)
			if placed*width+stranded != 5000 {
				t.Fatal("capacity accounting mismatch")
			}
			t.Logf("%s width=%d eligible=%d placed=%d stranded=%d", layout, width, eligible, placed, stranded)
			if w != nil {
				must(w.Write([]string{layout, strconv.Itoa(width), "5000", fmt.Sprint(eligible), fmt.Sprint(placed), fmt.Sprint(stranded)}))
			}
		}
	}
	if w != nil {
		w.Flush()
		must(w.Error())
	}
}
