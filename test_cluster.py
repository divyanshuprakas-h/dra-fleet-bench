"""Exercise the kubectl observation loop using deterministic responses."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from cluster import measure

class ObserverTest(unittest.TestCase):
    def observe(self, node, times):
        def reply(args, input=None):
            self.assertEqual(args[1:5], ['--context','lab-test','--namespace','default'])
            if 'get' in args:
                return json.dumps({'items':[{'metadata':{'name':'probe'},'spec':{'nodeName':node}}]}).encode()
            if 'create' in args:
                self.created.append(json.loads(input)['items'][0]['kind'])
            return b''
        self.created=[]
        data={'items':[{'kind':'Node','metadata':{'name':'n'}},
                       {'kind':'Pod','metadata':{'name':'probe'}}]}
        output=io.StringIO()
        with patch('cluster.subprocess.check_output',side_effect=reply), \
             patch('cluster.time.monotonic',side_effect=times), redirect_stdout(output):
            measure(data,'lab-test',1)
        return output.getvalue()

    def test_bound(self):
        self.assertIn('0.50 observed bindings/s', self.observe('n',[0,2]))
        self.assertEqual(self.created,['Node','Pod'])

    def test_wrong_node(self):
        with self.assertRaisesRegex(RuntimeError,'outside'):
            self.observe('other',[0,1])

    def test_pending(self):
        with self.assertRaises(TimeoutError):
            self.observe('',[0,181])
