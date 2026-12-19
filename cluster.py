"""Generate a lab inventory or measure time to observed Pod binding on KWOK."""
import argparse
import copy
import json
import subprocess
import time
from pathlib import Path

def fixture(nodes, workers, gang):
    raw = subprocess.check_output(['sh', str(Path(__file__).with_name('run.sh')), '-export', str(nodes)])
    data = json.loads(raw)
    items = data['items']
    claim, pod = items[-2:]
    del items[-2:]
    if gang:
        items.append(dict(apiVersion='scheduling.k8s.io/v1beta1', kind='PodGroup',
                          metadata=dict(name='bench-group', namespace='default'),
                          spec=dict(schedulingPolicy=dict(gang=dict(minCount=workers)))))
    for i in range(workers):
        c, p = copy.deepcopy((claim, pod))
        name = f'probe-{i}'
        c['metadata']['name'] = p['metadata']['name'] = name
        p['metadata']['labels'] = {'lab.example.com/batch':'bench'}
        p['spec']['resourceClaims'][0]['resourceClaimName'] = name
        if gang:
            p['spec']['schedulingGroup'] = dict(podGroupName='bench-group')
        items.extend([c,p])
    return data

def measure(data, context, workers):
    def kubectl(*args, stdin=None):
        return subprocess.check_output(['kubectl','--context',context,'--namespace','default',
                                        '--request-timeout=60s',*args],input=stdin)
    def create(items):
        kubectl('create','-f','-',stdin=json.dumps(dict(data,items=items)).encode())
    items = data['items']
    nodes = [x['metadata']['name'] for x in items if x['kind']=='Node']
    create([x for x in items if x['kind']!='Pod'])
    kubectl('wait','--for=condition=Ready','--timeout=120s',*['node/'+n for n in nodes])
    pending = {x['metadata']['name'] for x in items if x['kind']=='Pod'}
    start = time.monotonic()
    create([x for x in items if x['kind']=='Pod'])
    while pending:
        pods = json.loads(kubectl('get','pods','-l','lab.example.com/batch=bench','-o','json'))
        now = time.monotonic()-start
        for p in pods['items']:
            name = p['metadata']['name']
            if name in pending and p['spec'].get('nodeName'):
                if p['spec']['nodeName'] not in nodes:
                    raise RuntimeError('binding outside the synthetic fleet')
                pending.remove(name)
                print(f'{name},{now:.4f}',flush=True)
        if now>180 and pending:
            raise TimeoutError(f'{len(pending)} pods remain unbound')
        if pending:
            time.sleep(.2)
    print(f'{workers/now:.2f} observed bindings/s')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nodes',type=int,default=10)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--gang',action='store_true')
    parser.add_argument('--disposable-context',help='create lab objects on this KWOK context')
    a=parser.parse_args()
    if not 1<=a.workers<=a.nodes<=1250:
        parser.error('one gpu-7 per node, require 1 <= workers <= nodes <= 1250')
    data=fixture(a.nodes,a.workers,a.gang)
    if a.disposable_context:
        measure(data,a.disposable_context,a.workers)
    else:
        print(json.dumps(data,indent=2))
