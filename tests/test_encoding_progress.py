"""Server encoding progress is scoped to an active queue claim."""

import unittest
from unittest.mock import patch

from app import app
from app.encoding_queue import EncodingProgress


@patch("app.encoding_queue.slots")
class ProgressTests(unittest.TestCase):
    def test_reports_combined_video_time_and_stages(self, slots):
        claim = {"state": "processing", "worker": "current", "token": "job"}
        reporter = EncodingProgress(claim, 60)
        reporter.stage("Preparing video")
        reporter.stage("Encoding 480p", 1, 4)
        for seconds in [0, 30, 30.1, 29, 61]:
            reporter.timestamp(seconds)
        reporter.stage("Encoding 720p", 2, 4)
        reporter.timestamp(30)
        reporter.timestamp(60)
        reporter.stage("Creating poster", 3, 4)
        reporter.stage("Saving replay")
        events = [c.args[1]["$set"]["progress"] for c in slots.update_one.call_args_list]
        self.assertTrue(all(c.args[0] == claim for c in slots.update_one.call_args_list))
        self.assertEqual([e.get("percent") for e in events], [None, 0, 25, 50, 50, 75, 99, None, None])
        self.assertEqual(events[5], {"stage": "Encoding 720p", "version": 2, "versions": 2, "percent": 75})

    def test_single_pass_and_unknown_duration(self, slots):
        for duration, percent in [(None, None), (0, None), (10, 80)]:
            progress = EncodingProgress({}, duration)
            progress.stage("Encoding 480p", 1, 3)
            progress.timestamp(8)
            self.assertEqual(progress.current.get("percent"), percent)

    def test_telemetry_failure_cannot_fail_the_job(self, slots):
        slots.update_one.side_effect = [RuntimeError(), None]
        reporter = EncodingProgress({}, 60)
        with self.assertLogs("app.encoding_queue", level="WARNING"):
            reporter.stage("Encoding 480p", 1, 3)
        reporter.timestamp(30)
        self.assertEqual(reporter.current["percent"], 50)

    @patch("app.encoding_queue.get_single_document")
    def test_status_is_not_cached_and_only_shows_active_job(self, find, slots):
        doc = {"_id": "replay", "encoding_ticket": "private", "encoding_status": "processing"}
        find.return_value = doc
        slots.find_one.return_value = {"progress": {"stage": "Encoding 720p", "percent": 75}}
        client = app.test_client()
        url = "/api/videos/replay/encoding-status"
        response = client.get(url)
        self.assertTrue(response.cache_control.no_store)
        self.assertEqual(response.json["encoding_progress"]["percent"], 75)
        self.assertNotIn("private", response.get_data(as_text=True))
        slots.find_one.assert_called_once_with({"token": "private", "state": "processing"}, {"progress": 1})
        slots.find_one.return_value = None
        self.assertIsNone(client.get(url).json["encoding_progress"])
        for state in ["pending", "ready", "failed"]:
            doc["encoding_status"] = state
            response = client.get(url)
            self.assertEqual(response.json["encoding_status"], state)
            self.assertIsNone(response.json["encoding_progress"])
        self.assertEqual(slots.find_one.call_count, 2)
