import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from installer.recovery import snapper_policy as policy


class SnapperPolicyTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(policy.MODEL, SUBVOLUME="/", FSTYPE="btrfs", QGROUP="",
                           ALLOW_USERS="private")
        self.timers = dict.fromkeys(policy.TIMERS, "active")
        self.snapshots = "0,\n1,number\n2,\n3,\n4,number\n5,number"
        self.qgroups = "qgroupid rfer excl path\n1/14 99 71 private\n1/1 80 51 private"

    def run_query(self, *args):
        if args == ("findmnt", "-no", "FSTYPE", "--mountpoint", "/"):
            return "btrfs"
        if args == (*policy.SNAPPER, "get-config"):
            return "\n".join(f"{k},{v}" for k, v in self.config.items())
        if args == (*policy.SNAPPER, "list", "--columns", "number,cleanup"):
            return self.snapshots
        if args[:-1] == ("systemctl", "show", "--value", "--property=ActiveState"):
            return self.timers[args[-1]]
        if args == ("btrfs", "qgroup", "show", "--raw", "/"):
            return self.qgroups
        self.fail("unexpected command")

    def audit(self):
        def stat(path):
            self.assertEqual(path, "/")
            return SimpleNamespace(f_blocks=100, f_frsize=1, f_bavail=44, f_bfree=80)
        return policy.audit(self.run_query, stat)

    def model(self, command, expected):
        with patch("sys.stdout", new_callable=io.StringIO) as stream:
            self.assertEqual(policy.main(command.split()), expected)
        return json.loads(stream.getvalue())

    def test_exact_thresholds(self):
        for free, status, action in ((20, "normal", "monitor"), (19, "low", "review_retention"),
                                     (10, "low", "review_retention"), (9, "critical", "defer_large_writes"),
                                     (0, "critical", "defer_large_writes")):
            with self.subTest(free=free):
                result = self.model(f"simulate --total-gib 100 --free-gib {free}", int(free < 20))
                self.assertEqual(result["pressure"], status)
                self.assertEqual(result["action"], action)
                self.assertEqual(result["deficit_bytes"], (20 - free) * policy.GIB)

    def test_integer_rounding_and_stricter_existing_reserve(self):
        result = self.model("simulate --total-gib 64 --free-gib 4", 1)
        self.assertEqual(result["deficit_bytes"], 9448928052)
        self.config["FREE_LIMIT"] = "0.45"
        self.assertEqual(self.audit()["deficit_bytes"], 1)
        self.config["FREE_LIMIT"] = "0.01"
        self.assertEqual(self.audit()["reserve_bytes"], 20)
        self.assertIn("low_free_limit", self.audit()["findings"])

    def test_quota_budget_is_independent(self):
        result = self.model("simulate --total-gib 100 --free-gib 23 --used-gib 54", 1)
        self.assertEqual(result["excess_bytes"], 4 * policy.GIB)
        self.assertEqual(result["deficit_bytes"], 0)
        self.assertEqual(result["findings"], ["snapshot_budget_exceeded"])
        self.assertEqual(self.model("simulate --total-gib 100 --free-gib 23 --used-gib 50",
                                    0)["excess_bytes"], 0)

    def test_model_rejects_impossible_input(self):
        for size in ("--total-gib 0 --free-gib 0", "--total-gib 64 --free-gib -1",
                     "--total-gib 64 --free-gib 65", "--total-gib 64 --free-gib 25 --used-gib 40"):
            self.assertIn("error", self.model("simulate " + size, 2))

    def test_audit_without_snapper_reports_not_configured(self):
        def run(*args):
            if args == ("findmnt", "-no", "FSTYPE", "--mountpoint", "/"):
                return "btrfs"
            if args == (*policy.SNAPPER, "get-config"):
                return None
            if args == (*policy.SNAPPER, "list", "--columns", "number,cleanup"):
                return None
            if args[:-1] == ("systemctl", "show", "--value", "--property=ActiveState"):
                return "active"
            self.fail("unexpected command")

        def stat(path):
            self.assertEqual(path, "/")
            return SimpleNamespace(f_blocks=100, f_frsize=1, f_bavail=44, f_bfree=80)
        result = policy.audit(run, stat)
        self.assertEqual(result["action"], "install_retention")
        self.assertIn("snapper_not_configured", result["findings"])
        self.assertIsNone(result["snapshots"])
        self.assertEqual(result["qgroup"], "unset")

    def test_vm_template_excludes_current_and_manual_snapshots_from_managed_totals(self):
        self.config.update(TIMELINE_CREATE="no", TIMELINE_LIMIT_HOURLY="5", TIMELINE_LIMIT_DAILY="7")
        self.timers["snapper-timeline.timer"] = "inactive"
        result = self.audit()
        self.assertEqual(result["free_bytes"], 44)
        self.assertEqual(result["snapshots"], dict(unmanaged=2, number=3, timeline=0, other=0))
        self.assertEqual(result["qgroup"], "unset")
        self.assertIsNone(result["excess_bytes"])
        self.assertEqual(set(result["findings"]), {"TIMELINE_CREATE_disabled",
                         "TIMELINE_LIMIT_HOURLY_fixed", "TIMELINE_LIMIT_DAILY_fixed",
                         "snapper-timeline.timer_inactive"})
        self.assertNotIn("private", json.dumps(result))

    def test_unverified_group_cannot_imply_zero_usage(self):
        self.config["QGROUP"] = "1/1"
        result = self.audit()
        self.assertEqual(result["exclusive_bytes"], 51)
        self.assertNotIn("private", json.dumps(result))
        self.qgroups = None
        result = self.audit()
        self.assertIsNone(result["exclusive_bytes"])
        self.assertIn("qgroup_unverified", result["findings"])

    def test_inconsistent_qgroup_warning(self):
        response = SimpleNamespace(returncode=0, stdout=self.qgroups, stderr="WARNING: inconsistent")
        with patch.object(policy.subprocess, "run", return_value=response):
            self.assertIsNone(policy.exclusive_bytes("1/1", policy.query))

    def test_weak_minimums(self):
        self.config.update(NUMBER_MIN_AGE="0", NUMBER_LIMIT_IMPORTANT="0-15",
                           TIMELINE_LIMIT_DAILY="1-7")
        self.assertEqual(set(self.audit()["findings"]), {"NUMBER_MIN_AGE_short",
                         "NUMBER_LIMIT_IMPORTANT_weak_floor", "TIMELINE_LIMIT_DAILY_weak_floor"})

    def test_missing_or_invalid_providers(self):
        with patch.object(policy, "audit", side_effect=OSError("private")):
            self.assertNotIn("private", json.dumps(self.model("audit", 2)))
        for key, value in (("NUMBER_LIMIT", "14-2"), ("SPACE_LIMIT", "2.0"),
                           ("TIMELINE_CREATE", "maybe"), ("SUBVOLUME", "/elsewhere")):
            with self.subTest(key=key), patch.dict(self.config, {key: value}):
                with self.assertRaises(ValueError):
                    self.audit()
        with self.assertRaises(ValueError):
            policy.settings("FSTYPE,btrfs\nFSTYPE,btrfs\nSUBVOLUME,/")
        with self.assertRaises(ValueError):
            policy.counts("1,number\n2,")


if __name__ == "__main__":
    unittest.main()
