import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from module import receipt

ROOT = Path(__file__).parent


def event(seq, ident=None, body="fictional status"):
    return {"seq": seq, "id": ident or f"m{seq}", "body": body}


def page(*events, thread="t", snapshot="s"):
    return dict(thread=thread, snapshot=snapshot, events=list(events))


def fixture(*pages, last_seen=3, head=5):
    return dict(thread="t", snapshot="s", last_seen=last_seen, head=head, pages=list(pages))


def cli(path):
    return subprocess.run([sys.executable, "-B", str(ROOT / "module.py"), str(path)],
                          text=True, capture_output=True)


class CoverageTests(unittest.TestCase):
    def test_out_of_order(self):
        r = receipt(fixture(page(event(5)), page(event(4))))
        self.assertEqual(r["covered"], [4, 5])
        self.assertEqual(r["status"], "READY")

    def test_exact_replay_counted_but_not_a_conflict(self):
        r = receipt(fixture(page(event(4), event(5)), page(event(4))))
        self.assertEqual((r["status"], r["duplicates_ignored"]), ("READY", 1))

    def test_disagreeing_overlap(self):
        r = receipt(fixture(page(event(4), event(5)), page(event(4, body="changed"))))
        self.assertEqual((r["conflict"], r["covered"]), ([4], [5]))

    def test_same_identifier_cannot_occupy_two_positions(self):
        r = receipt(fixture(page(event(4, "same"), event(5, "same"))))
        self.assertEqual((r["conflict"], r["covered"]), ([4, 5], []))

    def test_forged_looking_id_same_position_different_ids_conflicts(self):
        r = receipt(fixture(page(event(4), event(4, "another"), event(5))))
        self.assertEqual(r["conflict"], [4])

    def test_other_snapshot_cannot_fill_gap(self):
        r = receipt(fixture(page(event(4)), page(event(5), snapshot="stale")))
        self.assertEqual((r["missing"], r["foreign_pages_ignored"]), ([5], 1))

    def test_other_thread_marks_hold_even_when_window_complete(self):
        r = receipt(fixture(page(event(4), event(5)), page(event(4), thread="elsewhere")))
        self.assertEqual((r["status"], r["foreign_pages_ignored"]), ("HOLD", 1))

    def test_events_past_head_are_invalid_evidence_not_extra_coverage(self):
        r = receipt(fixture(page(event(4), event(5), event(6))))
        self.assertEqual((r["status"], r["beyond_head"]), ("HOLD", [6]))

    def test_old_rows_are_permitted_overlap(self):
        r = receipt(fixture(page(event(3), event(4), event(5))))
        self.assertEqual((r["status"], r["old_rows_ignored"]), ("READY", 1))

    def test_empty_window_but_not_empty_data_for_nonempty_window(self):
        self.assertEqual(receipt(fixture(head=3))["status"], "READY")
        self.assertEqual(receipt(fixture())["missing"], [4, 5])

    def test_boolean_and_reversed_or_unbounded_window(self):
        for bad in (fixture(head=True), fixture(head=2), fixture(head=10004)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receipt(bad)

    def test_invalid_rows_are_rejected(self):
        for bad in (event(0), event(True), event(4, body=" "), {"seq": 4}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receipt(fixture(page(bad)))

    def test_demo_cli_is_hold_and_machine_readable(self):
        result = cli(ROOT / "demo.json")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["covered"], [11, 12, 15])
        self.assertEqual((payload["missing"], payload["conflict"]), ([13], [14]))

    def test_ready_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "ready.json"
            file.write_text(json.dumps(fixture(page(event(4), event(5)))), encoding="utf-8")
            result = cli(file)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["status"], "READY")

    def test_bad_json_and_duplicate_keys_are_stderr_only(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "invalid.json"
            for value in ["{", '{"thread":"a","thread":"b"}']:
                file.write_text(value, encoding="utf-8")
                result = cli(file)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("Invalid fixture:", result.stderr)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            result = cli(Path(folder) / "missing.json")
            self.assertEqual(result.returncode, 2)
            self.assertIn("Invalid fixture:", result.stderr)
