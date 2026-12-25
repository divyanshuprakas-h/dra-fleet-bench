# Reproducing a change

Use the [pinned checkout instructions](README.md#replay-the-offline-tests). Run
`sh check.sh` with KUBE_SRC set, then run `python3 build_view.py` and inspect
the diff. For quick Python changes, run `python3 -B -m unittest -v`.

For a scheduler change, run the affected phase on an isolated Linux host using
[the live instructions](LIVE.md#run-it-yourself). Include the workflow link,
Kubernetes revision, inventory shape, claim width, previous reservations and
observation window. Keep failed runs visible. If the change fixes a false pass,
include a negative test showing what the old check accepted.

Keep historical CSVs intact. Store new measurements separately and specify
which clock produced each column. For example, measuring when kubectl first
sees a Pod binding includes API and polling overhead. Report scheduler metrics
with the result label and sample count.

In the pull request, state what changed, which checks you ran and which
claims the evidence supports. Please omit credentials and kubeconfigs.
