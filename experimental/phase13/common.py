import sys, time, resource
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase12"))


def stamp():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.perf_counter_ns(), time.process_time_ns() + round(
        (r.ru_utime + r.ru_stime) * 1e9
    )


def cost(t):
    w, c = stamp()
    return dict(
        wall=w - t[0],
        cpu=c - t[1],
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


def schema():
    return dict(
        name="patch",
        version=1,
        fields={"revision": 16},
        actions={"advance": dict(effects=["revision+1"], when=[])},
        documentation="Apply one revision subject to a local limit.",
        partial=False,
    )
