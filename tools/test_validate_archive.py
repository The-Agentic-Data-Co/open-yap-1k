import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from validate_archive import (
    alignment_problems,
    audio_events_problems,
    bleed_problems,
    conversation_problems,
    missing_index_files,
    pair_session_problems,
    schema_for,
    signal_metrics_problems,
    verification_problems,
)


class VerificationValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        conversations = self.root / "conversations"
        conversations.mkdir()
        self.manifest = conversations / "manifest.json"
        self.manifest.write_text(json.dumps({
            "dataset_version": "2.0", "measurement_schema_version": 4,
        }))
        self.record = conversations / "verification.json"
        contents = self.manifest.read_bytes()
        self.entry = {
            "sha256": hashlib.sha256(contents).hexdigest(), "byteLength": len(contents),
        }

    def write_proof(self, files: dict) -> None:
        self.record.write_text(json.dumps({
            "version": 1, "measurement_schema_version": 4, "files": files,
        }))

    def test_accepts_matching_file_hashes(self) -> None:
        self.write_proof({"conversations/manifest.json": self.entry})
        self.assertEqual(verification_problems(self.root), [])

    def test_reports_changed_and_unverified_files(self) -> None:
        self.write_proof({"conversations/manifest.json": self.entry})
        self.manifest.write_text(self.manifest.read_text() + "\n")
        (self.root / "conversations" / "extra.json").write_text("{}")
        self.assertEqual(verification_problems(self.root), [
            "changed file: conversations/manifest.json",
            "unverified file: conversations/extra.json",
        ])

    def test_requires_proof_for_current_archives(self) -> None:
        self.assertEqual(verification_problems(self.root), ["missing conversations/verification.json"])

    def test_accepts_legacy_archives_without_proof(self) -> None:
        self.manifest.write_text(json.dumps({"dataset_version": "1.0"}))
        self.assertEqual(verification_problems(self.root), [])

    def test_reports_non_object_manifest_and_proof(self) -> None:
        for value in (None, [], "invalid", 1):
            with self.subTest(value=value):
                original = self.manifest.read_text()
                self.manifest.write_text(json.dumps(value))
                self.assertEqual(verification_problems(self.root), ["dataset manifest is not an object"])
                self.manifest.write_text(original)
                self.record.write_text(json.dumps(value))
                self.assertEqual(verification_problems(self.root), ["verification record is not an object"])

    def test_reports_invalid_measurement_versions(self) -> None:
        for version in (None, "4", True, -1):
            with self.subTest(version=version):
                self.manifest.write_text(json.dumps({"measurement_schema_version": version}))
                self.assertEqual(verification_problems(self.root), [
                    "invalid measurement_schema_version in dataset manifest",
                ])

    def test_reports_malformed_entries_and_continues(self) -> None:
        entries = [None, [], "invalid", 1, {},
                   {**self.entry, "sha256": "invalid"},
                   *({**self.entry, "byteLength": value} for value in (None, True, -1, 1.5))]
        for entry in entries:
            with self.subTest(entry=entry):
                self.write_proof({
                    "conversations/manifest.json": entry,
                    "conversations/missing.json": self.entry,
                })
                self.assertEqual(verification_problems(self.root), [
                    "invalid verification entry: conversations/manifest.json",
                    "missing or linked file: conversations/missing.json",
                ])


class SignalMetricsValidationTest(unittest.TestCase):
    def test_accepts_aligned_series(self) -> None:
        document = {
            "duration_seconds": 2,
            "step_seconds": 1,
            "measurement_count": 2,
            "snr_db": [20, None],
            "noise_floor_dbfs": [-50, -51],
            "clipping_pct": [0, 0.1],
        }

        self.assertEqual(signal_metrics_problems(document), [])

    def test_rejects_a_metric_array_with_the_wrong_length(self) -> None:
        document = {
            "duration_seconds": 2,
            "step_seconds": 1,
            "measurement_count": 2,
            "snr_db": [20],
            "noise_floor_dbfs": [-50, -51],
            "clipping_pct": [0, 0.1],
        }

        self.assertEqual(
            signal_metrics_problems(document),
            ["measurement_count is 2 but snr_db has 1 entries"],
        )

    def test_rejects_a_count_that_does_not_cover_the_duration(self) -> None:
        document = {
            "duration_seconds": 2.5,
            "step_seconds": 1,
            "measurement_count": 2,
            "snr_db": [20, 21],
            "noise_floor_dbfs": [-50, -51],
            "clipping_pct": [0, 0.1],
        }

        self.assertEqual(
            signal_metrics_problems(document),
            ["measurement_count is 2 but duration_seconds requires 3 entries"],
        )




class AlignmentValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        folder = Path(directory.name)
        self.transcript = folder / "speaker_a_transcript.json"
        self.transcript.write_text(json.dumps({"words": [{"word": "hi"}, {"word": "there"}]}))
        self.alignment = folder / "speaker_a_alignment.json"
        self.digest = hashlib.sha256(self.transcript.read_bytes()).hexdigest()

    def test_a_published_schema_covers_the_file(self) -> None:
        kind, schema = schema_for(self.alignment)
        self.assertEqual(kind, "word alignment")
        self.assertIn("transcript_sha256", schema["properties"])

    def test_accepts_the_transcript_it_was_made_from(self) -> None:
        document = {"transcript_sha256": self.digest, "words": [{}, {}]}
        self.assertEqual(alignment_problems(self.alignment, document), [])

    def test_reports_a_different_transcript_or_word_count(self) -> None:
        self.assertEqual(
            alignment_problems(self.alignment, {"transcript_sha256": "0" * 64, "words": [{}, {}]}),
            ["transcript_sha256 does not match speaker_a_transcript.json"],
        )
        self.assertEqual(
            alignment_problems(self.alignment, {"transcript_sha256": self.digest, "words": [{}]}),
            ["1 words, but speaker_a_transcript.json has 2"],
        )

    def test_leaves_a_malformed_transcript_to_its_own_schema_check(self) -> None:
        for body in ("not json", "[]"):
            self.transcript.write_text(body)
            digest = hashlib.sha256(self.transcript.read_bytes()).hexdigest()
            self.assertEqual(alignment_problems(self.alignment, {"transcript_sha256": digest, "words": []}), [])



class AudioEventsValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        folder = Path(directory.name)
        self.transcript = folder / "speaker_b_transcript.json"
        self.transcript.write_text(json.dumps({"words": []}))
        self.events = folder / "speaker_b_events.json"
        self.digest = hashlib.sha256(self.transcript.read_bytes()).hexdigest()

    def event(self, start: float, end: float, kind: str = "laughter") -> dict:
        return {
            "type": kind,
            "detail": "laughs",
            "start": start,
            "end": end,
            "tagger_start": start,
            "tagger_end": end,
            "overlaps_speech": False,
            "long_span": end - start > 5,
        }

    def document(self, events: list[dict]) -> dict:
        kinds = ("laughter", "cough", "throat_clear")
        return {
            "conversation_id": "conv_ab12cd34ef56",
            "speaker_index": "b",
            "transcript": "speaker_b_transcript.json",
            "transcript_sha256": self.digest,
            "pipeline_version": "1",
            "tagger": {
                "engine": "elevenlabs",
                "model": "scribe_v2",
                "seed": 1,
                "language_code": "en",
                "tagged_at": "2026-12-07T00:00:00Z",
            },
            "summary": {
                "events": len(events),
                "by_type": {k: sum(1 for e in events if e["type"] == k) for k in kinds},
                "long_spans": sum(1 for e in events if e["long_span"]),
                "tagger_events": len(events),
                "dropped": {"other_sound": 0, "partner": 0, "no_energy": 0},
            },
            "events": events,
        }

    def test_a_published_schema_covers_the_file(self) -> None:
        kind, schema = schema_for(self.events)
        self.assertEqual(kind, "audio events")
        from jsonschema import Draft202012Validator

        document = self.document([self.event(1.0, 1.5), self.event(2.0, 8.0, "cough")])
        document["events"][0]["tagger_start"] = 1.004
        self.assertEqual(list(Draft202012Validator(schema).iter_errors(document)), [])
        self.assertEqual(audio_events_problems(self.events, document), [])

    def test_reports_a_different_transcript(self) -> None:
        document = {**self.document([]), "transcript_sha256": "0" * 64}
        self.assertEqual(
            audio_events_problems(self.events, document), ["transcript_sha256 does not match speaker_b_transcript.json"]
        )

    def test_reports_events_out_of_order_or_miscounted(self) -> None:
        document = self.document([self.event(3.0, 3.5), self.event(1.0, 1.5)])
        document["summary"]["events"] = 3
        document["events"][1]["tagger_end"] = 1.4
        document["events"][0]["long_span"] = True
        self.assertEqual(
            audio_events_problems(self.events, document),
            [
                "an event lies outside the tagger's span",
                "events are not in order of start",
                "long_span does not match an event's length",
                "summary does not count the events",
                "summary.long_spans does not count the long spans",
            ],
        )

    def test_reports_tagger_totals_that_do_not_add_up(self) -> None:
        document = self.document([self.event(1.0, 1.5)])
        document["summary"]["dropped"]["partner"] = 2
        self.assertEqual(
            audio_events_problems(self.events, document),
            ["summary.tagger_events is not the events kept plus the events dropped"],
        )


class ConversationValidationTest(unittest.TestCase):
    def test_accepts_a_start_on_its_date(self) -> None:
        document = {"recorded_at": "2026-08-01", "recorded_at_utc": "2026-08-01T23:59:59Z"}
        self.assertEqual(conversation_problems(document), [])

    def test_reports_a_start_on_another_date(self) -> None:
        document = {"recorded_at": "2026-08-01", "recorded_at_utc": "2026-08-02T00:00:01Z"}
        self.assertEqual(conversation_problems(document), [
            "recorded_at 2026-08-01 is not the date of recorded_at_utc 2026-08-02T00:00:01Z",
        ])


class PairSessionValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.conversations = Path(directory.name) / "conversations"
        for name, pair, date in (
            ("conv_000000000001", ("spk_a", "spk_b"), "2026-08-01"),
            ("conv_000000000002", ("spk_b", "spk_a"), "2026-08-01"),
            ("conv_000000000003", ("spk_a", "spk_b"), "2026-08-02"),
            ("conv_000000000004", ("spk_a", "spk_c"), "2026-07-01"),
        ):
            folder = self.conversations / name
            folder.mkdir(parents=True)
            (folder / "meta.json").write_text(json.dumps({
                "speaker_a_id": pair[0], "speaker_b_id": pair[1], "recorded_at": date,
            }))
        self.sessions = {
            "conv_000000000001": {"pair_session_index": 1, "pair_session_count": 3},
            "conv_000000000002": {"pair_session_index": 2, "pair_session_count": 3},
            "conv_000000000003": {"pair_session_index": 3, "pair_session_count": 3},
            "conv_000000000004": {"pair_session_index": 1, "pair_session_count": 1},
        }

    def test_a_published_schema_covers_the_file(self) -> None:
        kind, schema = schema_for(self.conversations / "pair_sessions.json")
        self.assertEqual(kind, "pair sessions")
        self.assertIn("pair_session_index", schema["additionalProperties"]["properties"])

    def test_requires_the_file(self) -> None:
        (self.conversations / "bleed.json").write_text("{}")
        self.assertEqual(missing_index_files(self.conversations), ["missing conversations/pair_sessions.json"])
        (self.conversations / "pair_sessions.json").write_text(json.dumps(self.sessions))
        self.assertEqual(missing_index_files(self.conversations), [])

    def test_accepts_each_pair_numbered_in_date_order(self) -> None:
        self.assertEqual(pair_session_problems(self.conversations, self.sessions), [])

    def test_reports_a_missing_or_unknown_conversation(self) -> None:
        del self.sessions["conv_000000000004"]
        self.sessions["conv_00000000000f"] = {"pair_session_index": 1, "pair_session_count": 1}
        self.assertEqual(pair_session_problems(self.conversations, self.sessions), [
            "no entry for conv_000000000004",
            "conv_00000000000f is not a conversation in this archive",
        ])

    def test_reports_a_gap_a_wrong_count_and_an_order_against_the_dates(self) -> None:
        self.sessions["conv_000000000001"] = {"pair_session_index": 4, "pair_session_count": 2}
        self.sessions["conv_000000000003"] = {"pair_session_index": 1, "pair_session_count": 3}
        names = "conv_000000000003, conv_000000000002, conv_000000000001"
        self.assertEqual(pair_session_problems(self.conversations, self.sessions), [
            f"pair_session_index is not 1..3 for {names}",
            f"pair_session_count is not 3 for {names}",
            f"pair_session_index runs against recorded_at for {names}",
        ])
        self.sessions["conv_000000000001"] = {"pair_session_index": 3, "pair_session_count": 3}
        self.assertEqual(pair_session_problems(self.conversations, self.sessions), [
            f"pair_session_index runs against recorded_at for {names}",
        ])


def track(bleed: str) -> dict:
    return {"bleed": bleed, "level_db": 2.5 if bleed == "yes" else None}


class BleedValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.conversations = Path(directory.name) / "conversations"
        for name in ("conv_000000000001", "conv_000000000002", "conv_000000000003"):
            folder = self.conversations / name
            folder.mkdir(parents=True)
            for stem in ("speaker_a", "speaker_b"):
                (folder / f"{stem}_meta.json").write_text("{}")
        self.bleed = {
            "conv_000000000001": {"bleed": "yes", "detector_version": 3, "tracks": {
                "speaker_a": track("yes"), "speaker_b": track("no"),
            }},
            "conv_000000000002": {"bleed": "no", "detector_version": 3, "tracks": {
                "speaker_a": track("no"), "speaker_b": track("no"),
            }},
            "conv_000000000003": {"bleed": "unknown", "detector_version": 3, "tracks": {
                "speaker_a": track("no"), "speaker_b": track("unknown"),
            }},
        }

    def test_a_published_schema_covers_the_file(self) -> None:
        from jsonschema import Draft202012Validator

        kind, schema = schema_for(self.conversations / "bleed.json")
        self.assertEqual(kind, "bleed")
        self.assertEqual(list(Draft202012Validator(schema).iter_errors(self.bleed)), [])
        self.bleed["conv_000000000001"]["tracks"]["speaker_a"]["bleed"] = "maybe"
        self.assertNotEqual(list(Draft202012Validator(schema).iter_errors(self.bleed)), [])

    def test_requires_the_file(self) -> None:
        (self.conversations / "pair_sessions.json").write_text("{}")
        self.assertEqual(missing_index_files(self.conversations), ["missing conversations/bleed.json"])

    def test_accepts_consistent_verdicts(self) -> None:
        self.assertEqual(bleed_problems(self.conversations, self.bleed), [])

    def test_reports_a_missing_or_unknown_conversation_and_a_missing_track(self) -> None:
        del self.bleed["conv_000000000003"]
        self.bleed["conv_00000000000f"] = self.bleed["conv_000000000002"]
        del self.bleed["conv_000000000002"]["tracks"]["speaker_b"]
        self.assertEqual(bleed_problems(self.conversations, self.bleed), [
            "no entry for conv_000000000003",
            "conv_00000000000f is not a conversation in this archive",
            "conv_000000000002: tracks ['speaker_a'] are not the tracks ['speaker_a', 'speaker_b']",
        ])

    def test_reports_a_level_without_bleed_and_a_verdict_its_tracks_do_not_give(self) -> None:
        self.bleed["conv_000000000001"]["tracks"]["speaker_a"] = {"bleed": "yes", "level_db": None}
        self.bleed["conv_000000000002"]["tracks"]["speaker_a"] = {"bleed": "no", "level_db": 1.0}
        self.bleed["conv_000000000003"]["tracks"]["speaker_b"] = track("no")
        self.assertEqual(bleed_problems(self.conversations, self.bleed), [
            "conv_000000000001: speaker_a level_db must be set exactly when bleed is yes",
            "conv_000000000002: speaker_a level_db must be set exactly when bleed is yes",
            "conv_000000000003: bleed is unknown but its tracks give no",
        ])


if __name__ == "__main__":
    unittest.main()
