import unittest
from live import objects
from scale import inventory, burst

class LiveFixtures(unittest.TestCase):
    def test_matrix(self):
        for group in (False, True):
            for shape in ((6,6),(8,4)):
                nodes, slices, claims, pods = objects('case',shape,group)
                self.assertEqual([len(x['spec']['devices']) for x in slices],list(shape))
                self.assertEqual(len(claims),3+int(group))
                self.assertEqual(len(pods),3)
                for pod,claim in zip(pods,claims):
                    self.assertEqual(pod['spec']['resourceClaims'][0]['resourceClaimName'],claim['metadata']['name'])
                    self.assertEqual('schedulingGroup' in pod['spec'],group)
                for n,s in zip(nodes,slices):
                    self.assertEqual(n['metadata']['name'],s['spec']['pool']['name'])
                    self.assertEqual(n['metadata']['name'],s['spec']['nodeName'])

    def test_scale(self):
        names=set()
        for node,s in inventory(0,1250):
            self.assertEqual(node['metadata']['name'],s['spec']['nodeName'])
            self.assertEqual(len(s['spec']['devices']),8)
            names.add(s['spec']['pool']['name'])
        self.assertEqual(len(names),1250)
        ids=set()
        for size in (10,125,1250):
            for trial in range(1, 4):
                claims,pods=burst(size, trial)
                for c,p in zip(claims,pods):
                    ids.add(c['metadata']['name'])
                    self.assertEqual(c['metadata']['name'],p['spec']['resourceClaims'][0]['resourceClaimName'])
                    self.assertEqual(c['spec']['devices']['requests'][0]['exactly']['count'],1)
        self.assertEqual(len(ids),144)


class QuotaReadiness(unittest.TestCase):
    def test_retry(self):
        from unittest.mock import patch
        from subprocess import CompletedProcess
        from live import apply_quota
        error = CompletedProcess([], 1, '', 'failed calling webhook kueue-webhook-service')
        ok = CompletedProcess([], 0, '', '')
        with patch('live.subprocess.run', side_effect=[error,ok,error,ok]) as run, patch('live.time.sleep'):
            apply_quota()
        self.assertEqual([('--dry-run=server' in call.args[0]) for call in run.call_args_list],
                         [True,True,False,False])

    def test_validation_error_stops(self):
        from unittest.mock import patch
        from subprocess import CompletedProcess
        from live import apply_quota
        with patch('live.subprocess.run',return_value=CompletedProcess([],1,'','bad field')) as run:
            with self.assertRaisesRegex(RuntimeError,'bad field'):
                apply_quota()
            run.assert_called_once()


class Evidence(unittest.TestCase):
    def test_failure_cause_and_uid(self):
        from live import pending_signals
        pod = {"metadata": {"name": "probe", "uid": "new"}}
        def event(message, uid="new"):
            return {"reason": "FailedScheduling", "message": message, "involvedObject": {"uid": uid}}
        dra = "0/9 nodes are available: 2 cannot allocate all claims"
        gang = "pod group is unschedulable, minCount (3) cannot be satisfied"
        self.assertFalse(pending_signals(pod, [event("Insufficient cpu"), event(dra, "old")]))
        self.assertEqual(pending_signals(pod, [event(dra)]), {"dra"})
        self.assertEqual(pending_signals(pod, [event(gang)]), {"gang"})

    def test_current_job_only(self):
        from live import owned_by_probe
        def child(uid, controller=True):
            return {"metadata": {"ownerReferences": [{"kind": "Job", "name": "lab-quota-probe",
                                                      "uid": uid, "controller": controller}]}}
        unrelated = [{"metadata": {}}, child("old"), child("new", False)]
        self.assertEqual(owned_by_probe(unrelated, "new"), [])
        self.assertEqual(owned_by_probe(unrelated + [child("new")], "new"), [child("new")])


class Metrics(unittest.TestCase):
    def test_only_successful_attempts(self):
        from scheduler_metrics import counters, describe
        prefix = 'scheduler_scheduling_attempt_duration_seconds_'
        data = '\n'.join(prefix + line for line in (
            'count{profile="default-scheduler",result="scheduled"} 17',
            'sum{profile="default-scheduler",result="scheduled"} 0.25',
            'count{result="unschedulable"} 30'))
        self.assertEqual(counters(data), (17, 0.25))
        with self.assertRaises(ValueError):
            counters("")
        with self.assertRaises(ValueError):
            describe((17, 0.25), (1, 0.1))


class LiveDecisions(unittest.TestCase):
    """Exercise the final pass/fail decisions without waiting for a cluster."""

    def run_matrix(self, even_reason, group_reason):
        from unittest.mock import patch
        import live
        pods, allocations, events = [], {}, {}
        for prefix, shape, group, bindings in (
            ("packed", (8, 4), False, 3), ("grouped", (8, 4), True, 3),
            ("even", (6, 6), False, 2), ("blocked", (6, 6), True, 0),
        ):
            nodes, slices, _, batch = objects(prefix, shape, group)
            pods.extend(batch)
            for i, pod in enumerate(batch):
                name = pod["metadata"]["name"]
                pod["metadata"]["uid"] = name
                if i >= bindings:
                    reason = even_reason if prefix == "even" else group_reason
                    if prefix == "blocked" and i == 2:
                        reason = "2 cannot allocate all claims"
                    events[name] = {"items": [{"involvedObject": {"uid": name},
                                    "reason": "FailedScheduling", "message": reason}]}
                    continue
                index = i % 2
                node = nodes[index]["metadata"]["name"]
                pod["spec"]["nodeName"] = node
                offset = 4 * (i // 2)
                results = [{"driver": "gpu.lab.example.com", "pool": node, "device": d["name"]}
                           for d in slices[index]["spec"]["devices"][offset:offset+4]]
                allocations[name] = {"status": {"allocation": {"devices": {"results": results}}}}

        def read(kind, *args):
            if kind == "pods":
                return {"items": pods}
            if kind == "events":
                return events[args[-1].split("=")[-1]]
            return allocations[args[0]]

        with patch("live.create"), patch("live.ready"), patch("live.get", side_effect=read), \
                patch("live.time.monotonic", side_effect=[0, 180, 180]), patch("live.report"):
            live.matrix()

    def test_matrix_needs_both_causes(self):
        dra = "2 cannot allocate all claims"
        gang = "minCount (3) cannot be satisfied"
        self.run_matrix(dra, gang)
        with self.assertRaisesRegex(RuntimeError, "missing expected"):
            self.run_matrix("Insufficient cpu", gang)
        with self.assertRaisesRegex(RuntimeError, "incomplete scheduling"):
            self.run_matrix(dra, dra)

    def test_unrelated_admission_cannot_pass_quota(self):
        from unittest.mock import patch
        import live
        owner = {"kind": "Job", "controller": True, "uid": "now", "name": "lab-quota-probe"}
        metadata = {"ownerReferences": [owner]}
        admitted = {"conditions": [{"type": "Admitted", "status": "True"}],
                    "admission": {"podSetAssignments": [{"resourceUsage": {"example.com/gpu": "8"}}]}}
        ours = {"metadata": metadata}
        responses = {
            "job": {"metadata": {"uid": "now"}},
            "pods": {"items": [{"metadata": metadata, "spec": {"nodeName": "lab-node-0000"}}]},
            "workloads.kueue.x-k8s.io": {"items": [{"metadata": {}, "status": admitted}, ours]},
        }
        with patch("live.create"), patch("live.ready"), patch("live.apply_quota"), \
                patch("live.time.sleep"), patch("live.get", side_effect=lambda kind, *args: responses[kind]), \
                patch("live.report") as report:
            with self.assertRaisesRegex(RuntimeError, "not observed"):
                live.quota()
            report.assert_not_called()
            ours["status"] = admitted
            live.quota()
            report.assert_called_once()
