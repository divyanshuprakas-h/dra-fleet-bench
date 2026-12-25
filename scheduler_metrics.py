"""Read aggregate scheduler counters inside the disposable kind control plane."""
import subprocess
from live import kubectl, report


def counters(text):
    prefix = "scheduler_scheduling_attempt_duration_seconds_"
    totals = {"count": 0, "sum": 0}
    found = set()
    for line in text.splitlines():
        if not line.startswith(prefix) or 'result="scheduled"' not in line:
            continue
        key = line[len(prefix):].split("{", 1)[0]
        if key in totals:
            totals[key] += float(line.split()[1])
            found.add(key)
    if found != set(totals):
        raise ValueError("scheduled histogram missing")
    return totals["count"], totals["sum"]


def reader():
    context = kubectl("config", "current-context").decode().strip()
    if not context.startswith("kind-dra-lab-"):
        raise RuntimeError("expected a disposable kind lab")
    node = context[5:] + "-control-plane"
    account = "dra-metrics"
    kubectl("create", "serviceaccount", account)
    kubectl("create", "clusterrole", account, "--verb=get", "--non-resource-url=/metrics")
    kubectl("create", "clusterrolebinding", account, "--clusterrole="+account,
            "--serviceaccount=default:"+account)
    token = kubectl("create", "token", account, "--duration=20m").decode().strip()
    command = ["docker", "exec", "-i", node, "curl"]
    if subprocess.call(command + ["--version"], stdout=subprocess.DEVNULL):
        command = ["docker", "run", "--rm", "-i", "--network=container:"+node, "curlimages/curl:8.12.1"]

    def sample():
        # The scheduler uses a self-signed certificate on container loopback.
        data = subprocess.check_output(command + ["-ksSf", "--max-time", "8", "--config", "-",
            "https://127.0.0.1:10259/metrics"], text=True,
            input='header = "Authorization: Bearer '+token+'"\n')
        return counters(data)
    return sample


def describe(before, after):
    count, seconds = (b-a for a, b in zip(before, after))
    if count <= 0 or seconds < 0:
        raise ValueError("scheduler counters stalled or reset")
    report(f"Scheduler-wide successful attempts: {count:g}, mean {1000*seconds/count:.3f} ms")
