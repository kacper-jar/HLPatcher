import subprocess
import sys
from pathlib import Path

from patcher.core import InstanceLock

PROJECT_DIR = Path(__file__).resolve().parents[2]
HOLD_THE_LOCK = """
import sys
from pathlib import Path
from patcher.core import InstanceLock

lock = InstanceLock(Path(sys.argv[1]))
print(lock.acquire(), flush=True)
sys.stdin.read()
"""


def test_a_second_instance_gets_the_lock_only_after_the_first_one_exits(tmp_path):
    path = tmp_path / "HLPatcher.lock"
    first = subprocess.Popen([sys.executable, "-c", HOLD_THE_LOCK, str(path)], cwd=PROJECT_DIR,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert first.stdout.readline() == "True\n"
        assert not InstanceLock(path).acquire()
    finally:
        first.communicate(timeout=10)

    assert first.returncode == 0
    assert InstanceLock(path).acquire()
