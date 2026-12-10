from unittest import TestCase

from app.domain.contracts import POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.workflow import apply

CONTEXT = {"actor": "demo-viewer", "role": "viewer", "generation": 1, "revision": 1}


class WorkflowTests(TestCase):
    def result(self, query, records=RECORDS, policy=POLICY):
        return evaluate(query, records, policy, CONTEXT)

    def test_live_change_recomputes_result(self):
        query = {'text': 'new pier', 'minute': 1380, 'line': 'N2'}
        change = apply('publish_alias', {'edition': 1, 'alias': 'new pier', 'station': 'NT-22', 'line': 'N2'}, RECORDS, POLICY, CONTEXT)
        by_id = {row["id"]: row for row in RECORDS}
        for record in change.get("changes", []):
            if record.get("withdrawn"):
                by_id.pop(record["id"], None)
            else:
                by_id[record["id"]] = record
        before = self.result(query)["items"]
        after = self.result(query, list(by_id.values()), change.get("policy", POLICY))["items"]
        key = lambda matches: matches[0]["id"] if matches else None
        self.assertEqual(key(after), 'NT-22')
        self.assertNotEqual(key(before), key(after))

    def test_ask_direction_for_equal_aliases(self):
        query = {'text': 'dock', 'minute': 1380, 'line': None}
        result = self.result(query)
        self.assertEqual(result["status"], 'ask_direction')

    def test_ask_destination_for_empty_words(self):
        query = {'text': '!?\u3000', 'minute': 1380, 'line': 'N2'}
        result = self.result(query)
        self.assertEqual(result["status"], 'ask_destination')

    def test_accessibility_disambiguates(self):
        query = {'text': 'dock', 'minute': 1380, 'line': None, 'step_free': True}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'NT-22')

    def test_midnight_window_excludes_end(self):
        query = {'text': 'dock', 'minute': 100, 'line': 'N2'}
        result = self.result(query)
        self.assertEqual(result["items"], [])

    def test_midnight_window_keeps_after_midnight(self):
        query = {'text': 'dock', 'minute': 0, 'line': 'N2'}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'NT-22')

    def test_reject_invalid_minute(self):
        query = {'text': 'new pier', 'minute': 1440, 'line': 'N2'}
        with self.assertRaises(ValueError):
            self.result(query)

    def test_reject_bad_direction(self):
        query = {'text': 'new pier', 'minute': 1380, 'line': 'N2', 'direction': 'backwards'}
        with self.assertRaises(ValueError):
            self.result(query)

    def test_publish_uses_dictionary_fence(self):
        payload = {'edition': 0, 'alias': 'new pier', 'station': 'NT-22', 'line': 'N2'}
        with self.assertRaisesRegex(ValueError, '换版'):
            apply('publish_alias', payload, RECORDS, POLICY, CONTEXT)
