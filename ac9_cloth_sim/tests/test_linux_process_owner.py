# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux: a solver process ends when the process that started it is gone (a crashed or killed Blender)."""
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

SOLVER = Path(__file__).resolve().parents[1] / 'solver'
sys.path.insert(0, str(SOLVER))
import process_tree as PT  # noqa: E402

WORKER = f'import sys,time; sys.path.insert(0,{str(SOLVER)!r}); import process_tree as P; P.join_owned_job(); time.sleep(60)'
OWNER = (f'import sys,time; sys.path.insert(0,{str(SOLVER)!r}); import process_tree as P; '
         f'p=P.OwnedProcess([sys.executable,"-c",{WORKER!r}]); print(p.pid,flush=True); time.sleep(60)')


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux process ownership')
class OwnerTests(unittest.TestCase):
    def wait_gone(self, pid, seconds=10.0):
        end = time.monotonic() + seconds
        while PT.process_alive(pid):
            if time.monotonic() > end:
                return False
            time.sleep(0.05)
        return True

    def test_worker_ends_with_a_killed_owner(self):
        owner = subprocess.Popen([sys.executable, '-c', OWNER], stdout=subprocess.PIPE, text=True)
        worker = None
        try:
            worker = int(owner.stdout.readline())
            time.sleep(2 * PT.OWNER_POLL_S)
            self.assertTrue(PT.process_alive(worker), 'the worker stays while its owner lives')
            owner.kill()
            owner.wait()
            self.assertTrue(self.wait_gone(worker), 'the worker was left behind')
        finally:
            owner.kill()
            owner.wait()
            owner.stdout.close()
            if worker and PT.process_alive(worker):
                os.kill(worker, signal.SIGKILL)

    def test_owned_process_names_its_owner(self):
        child = PT.OwnedProcess([sys.executable, '-c', f'import os; print(os.environ[{PT.OWNER_KEY!r}])'],
                                stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(int(child.stdout.read()), os.getpid())
            self.assertEqual(child.wait(10), 0)
        finally:
            child.stdout.close()

    def test_unreaped_child_is_not_alive(self):
        child = subprocess.Popen([sys.executable, '-c', 'pass'])
        try:
            self.assertTrue(self.wait_gone(child.pid))
        finally:
            child.wait()


if __name__ == '__main__':
    unittest.main()
