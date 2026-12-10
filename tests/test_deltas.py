import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.access import Actor
from app.domain.contracts import RECORDS
from app.errors import BusinessError, Conflict, Forbidden
from app.service import CatalogService


class DeltaTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.service = CatalogService(Path(folder.name) / "catalog.db")
        self.staff = Actor("release-desk", "publisher")
        self.release = self.service.seed()
        self.seed_ceiling = self.release["high_water"]

    def draft(self, key="delta-fixture", sequence=1, withdrawn=False):
        event = {"id": key, "sequence": sequence, "withdrawn": withdrawn,
                 "record": {"id": key, "title": "输入游标复核件"}}
        return self.service.edit(self.staff, "ingest", {"events": [event]}, f"{key}-{sequence}")

    def register_batch(self):
        temporary = [{"id": f"T-{index}", "sequence": 1,
                      "record": {"id": f"T-{index}", "name": f"temporary {index}", "line": "N1",
                                 "direction": "in", "start": 0, "end": 1439,
                                 "closed": False, "step_free": False}} for index in range(8)]
        renamed = [{"id": row["id"], "sequence": 2, "record": {**row, "name": row["name"] + " new"}}
                   for row in RECORDS]
        self.service.edit(self.staff, "ingest", {"events": temporary + renamed}, "batch")
        return temporary, renamed

    def publish(self, expected, key="publish"):
        return self.service.edit(self.staff, "publish", {"expected_generation": expected,
                                                          "revision": self.release["revision"]}, key)

    def test_rollback_marks_stations_by_the_release_roster_not_the_input_high_water(self):
        temporary, renamed = self.register_batch()
        published = self.publish(self.release["generation"])
        rolled = self.service.edit(self.staff, "rollback", {
            "expected_generation": published["generation"],
            "target_generation": self.release["generation"]}, "rollback")
        page = self.service.deltas(self.staff, self.seed_ceiling, published["high_water"])
        self.assertEqual(page["published_generation"], rolled["generation"])
        pending = {row["id"] for row in page["changes"] if row["after_publication"]}
        enabled = {row["id"] for row in page["changes"] if not row["after_publication"]}
        # The eight provisional stops never joined the rolled-back roster and still need review.
        self.assertEqual(pending, {row["id"] for row in temporary})
        # The renamed stops are on the roster under their new names and are already in service.
        self.assertEqual(enabled, {row["id"] for row in renamed})
        for row in renamed:
            found = self.service.search(self.staff, {"text": row["record"]["name"],
                                                     "minute": row["record"]["start"],
                                                     "line": row["record"]["line"]})
            self.assertEqual(found["items"][0]["id"], row["id"])
        for row in RECORDS:
            old = self.service.search(self.staff, {"text": row["name"], "minute": row["start"],
                                                   "line": row["line"]})
            self.assertEqual(old["items"], [])

    def test_pages_keep_the_edition_named_by_the_slip_across_a_roster_switch(self):
        self.register_batch()
        published = self.publish(self.release["generation"])
        ceiling = published["high_water"]
        pinned = published["generation"]
        first = self.service.deltas(self.staff, self.seed_ceiling, ceiling, 6, pinned)
        self.assertEqual(first["published_generation"], pinned)
        self.assertFalse(any(row["after_publication"] for row in first["changes"]))
        # The live roster is switched between pages, exactly as when the other vehicle reloads.
        switched = self.service.edit(self.staff, "rollback", {
            "expected_generation": published["generation"],
            "target_generation": self.release["generation"]}, "switch-publish")
        self.assertGreater(switched["generation"], published["generation"])
        second = self.service.deltas(self.staff, first["after"], first["ceiling"], 100, pinned)
        self.assertEqual(second["published_generation"], pinned)
        self.assertFalse(any(row["after_publication"] for row in second["changes"]))
        live = self.service.deltas(self.staff, self.seed_ceiling, ceiling)
        self.assertEqual(live["published_generation"], switched["generation"])
        pending = {row["id"] for row in live["changes"] if row["after_publication"]}
        self.assertEqual(len(pending), 8)
        self.assertEqual(sum(row["after_publication"] for row in live["changes"]), 8)

    def test_disconnected_retry_repeats_the_page_without_duplication_or_omission(self):
        self.register_batch()
        published = self.publish(self.release["generation"])
        ceiling = published["high_water"]
        pinned = published["generation"]
        seen, after, switched = [], self.seed_ceiling, False
        while True:
            page = self.service.deltas(self.staff, after, ceiling, 3, pinned)
            retried = self.service.deltas(self.staff, after, ceiling, 3, pinned)
            # A dropped connection re-reads the same cursor window; the same slip and edition
            # must answer with the same station list.
            self.assertEqual(page, retried)
            if not switched:
                self.publish(published["generation"], "retry-publish")
                switched = True
            seen.extend(row["change"] for row in page["changes"])
            if not page["has_more"]:
                break
            after = page["after"]
        self.assertEqual(seen, list(range(self.seed_ceiling + 1, ceiling + 1)))
        self.assertEqual(len(seen), len(set(seen)))

    def test_page_bounds_do_not_move_with_new_writes(self):
        first = self.service.deltas(self.staff, limit=1)
        self.draft()
        remaining = self.service.deltas(self.staff, first["after"], first["ceiling"], 100)
        self.assertEqual(remaining["after"], first["ceiling"])
        self.assertNotIn("delta-fixture", {record["id"] for record in remaining["changes"]})

    def test_page_exposes_sequences_and_tombstones(self):
        self.draft()
        self.draft(sequence=2, withdrawn=True)
        page = self.service.deltas(self.staff, self.seed_ceiling)
        self.assertEqual([(row["sequence"], row["withdrawn"]) for row in page["changes"]],
                         [(1, False), (2, True)])
        self.assertTrue(all("record" not in row for row in page["changes"]))

    def test_draft_ahead_is_reset_after_publish(self):
        key = RECORDS[0]["id"]
        current = self.service.deltas(self.staff, self.seed_ceiling)
        self.assertFalse(current["changes"])
        self.service.edit(self.staff, "ingest", {"events": [{"id": key, "sequence": 2,
                          "record": RECORDS[0]}]}, "retake-ingest")
        page = self.service.deltas(self.staff, self.seed_ceiling)
        self.assertTrue(page["changes"][0]["after_publication"])
        published = self.service.edit(self.staff, "publish", {"expected_generation": self.release["generation"],
                                      "revision": self.release["revision"]}, "retake-publish")
        again = self.service.deltas(self.staff, self.seed_ceiling, page["ceiling"])
        self.assertFalse(again["changes"][0]["after_publication"])
        self.assertEqual(again["published_generation"], published["generation"])

    def test_bad_cursor_and_limit_fail_structurally(self):
        with self.assertRaises(Conflict):
            self.service.deltas(self.staff, after=self.seed_ceiling + 1)
        with self.assertRaises(BusinessError):
            self.service.deltas(self.staff, limit=101)

    def test_viewer_cannot_read_draft_metadata(self):
        with self.assertRaises(Forbidden):
            self.service.deltas(Actor("reader", "viewer"))

    def test_rollback_requires_explicit_existing_target(self):
        with self.assertRaises(BusinessError):
            self.service.edit(self.staff, "rollback", {"expected_generation": self.release["generation"]}, "bad")
