#!/bin/sh
set -eu
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
cd "${KUBE_SRC:-$here/../kubernetes-lab}"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
FIT_CSV="$tmp" go test -count=1 -v "$here/lab.go" "$here/fragmentation_test.go" >&2
cat "$tmp"
