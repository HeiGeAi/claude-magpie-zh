"""Schedule detached jobs without launching an app or a child process."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import claude_magpie_zh as cmz


class DelayedSwapTests(unittest.TestCase):
    def schedule(self, root, name):
        return cmz.schedule_delayed_swap(
            staged_app=root / name / "Claude.app", target_app=root / "destination",
            backup_dir=root / "backup", lang="zh-CN", relaunch_mode="none", delay_sec=0,
        )

    def test_two_jobs_never_share_a_script_or_log(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp), \
                patch.object(cmz.subprocess, "Popen") as spawn:
            root = Path(tmp)
            logs = [self.schedule(root, name) for name in ("first-job", "second-job")]
            self.assertNotEqual(*logs)
            self.assertEqual(spawn.call_count, 2)
            for job, expected in zip(spawn.call_args_list, ("first-job", "second-job")):
                self.assertIn(expected, job.args[0][-1])
            self.assertEqual(set(root.iterdir()), set(logs))
            for log in logs:
                self.assertEqual(log.stat().st_mode & 0o777, 0o600)

    def test_spawn_failure_leaves_no_script_or_empty_log(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp), \
                patch.object(cmz.subprocess, "Popen", side_effect=OSError("simulated")):
            with self.assertRaises(OSError):
                self.schedule(Path(tmp), "job")
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_job_cleans_only_its_own_empty_staging_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "tempdir", tmp), \
                patch.object(cmz.subprocess, "Popen") as spawn, \
                patch.object(cmz, "swap_staged_into_place") as swap:
            root = Path(tmp)
            for owned in (False, True):
                folder = root / str(owned)
                folder.mkdir()
                cmz.schedule_delayed_swap(
                    staged_app=folder / "Claude.app", target_app=root / "target",
                    backup_dir=root / "backup", lang="zh-CN", relaunch_mode="none",
                    delay_sec=0, cleanup_stage=owned,
                )
                with patch.object(cmz.sys, "path", list(cmz.sys.path)):
                    exec(spawn.call_args.args[0][-1], {})
                self.assertEqual(folder.exists(), not owned)
            self.assertEqual(swap.call_count, 2)
