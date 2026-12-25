#!/bin/sh
set -eu
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
cd "$here"
export KUBE_SRC=$(cd "${KUBE_SRC:-$here/../kubernetes-lab}" && pwd)
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
(cd "$KUBE_SRC" && go test -c -o "$tmp/validate" "$here/fixtures_test.go")
check() {
  echo "$*"
  python3 "$@" > "$tmp/fixture.json"
  FIXTURE="$tmp/fixture.json" "$tmp/validate" -test.v
}
check cluster.py --nodes 1250 --workers 4 --gang
check cluster.py --nodes 10 --workers 4
for layout in packed even; do
  check placement.py "$layout"
  check placement.py "$layout" --gang
done
check -c 'import json, edges; print(json.dumps({"items": [obj for case in ("tainted","tolerated","split","local","unrestricted") for obj in edges.device_case(case)]}))'
