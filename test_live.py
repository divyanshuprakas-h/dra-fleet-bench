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
            claims,pods=burst(size)
            for c,p in zip(claims,pods):
                ids.add(c['metadata']['name'])
                self.assertEqual(c['metadata']['name'],p['spec']['resourceClaims'][0]['resourceClaimName'])
                self.assertEqual(c['spec']['devices']['requests'][0]['exactly']['count'],1)
        self.assertEqual(len(ids),24)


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
