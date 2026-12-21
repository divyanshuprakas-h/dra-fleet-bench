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
