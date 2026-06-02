import sys
import time

from cogvault.jobs.detach import spawn_detached


def test_spawn_detached_returns_pid():
    pid = spawn_detached([sys.executable, "-c", "import time; time.sleep(0.05)"])
    assert isinstance(pid, int) and pid > 0
    # let it finish so we don't leave a zombie
    time.sleep(0.3)
