#!/bin/sh
# Repeat the deterministic offline checks without touching a cluster.
set -eu
cd "$(dirname "$0")"
export KUBE_SRC=$(cd "${KUBE_SRC:-../kubernetes-lab}" && pwd)
export PYTHONDONTWRITEBYTECODE=1
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
sh run.sh test
sh fragmentation.sh > "$dir/observed.csv"
cmp fragmentation.csv "$dir/observed.csv"
python3 verify.py
python3 capacity.py
python3 -m unittest -v
python3 placement.py packed --gang > "$dir/template.json"
cmp template.json "$dir/template.json"
sh check-fixtures.sh
(cd "$KUBE_SRC" && go test -count=1 ./pkg/scheduler/framework/plugins/gangscheduling)
echo "All offline checks passed"
