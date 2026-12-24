"""Per-process CPU and Linux RSS HWM, reset at beginning of each trial."""
import time
from pathlib import Path
def reset():
    try:
        Path('/proc/self/clear_refs').write_text('5')
    except OSError as exc:
        raise RuntimeError('Linux /proc/self/clear_refs reset is required for per-trial RSS') from exc
    return time.process_time_ns()
def read(start):
    hwm=int(next(x.split()[1] for x in Path('/proc/self/status').read_text().splitlines() if x.startswith('VmHWM:')))
    return {'cpu_ms':(time.process_time_ns()-start)/1e6,'peak_rss_mib':hwm/1024}
