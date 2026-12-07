"""Check a delivered Open Yap 1K archive against the published schemas.

Run this on a corpus you have received, before you build a pipeline on it. It
validates every JSON file against `data/schema/`, checks the folder layout, and
reports what is missing rather than stopping at the first problem.

Version 4 archives also require matching SHA-256 hashes for every delivered file.
This checks file identity, not the accuracy of the audio measurements.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = REPO_ROOT / "data" / "schema"

# Which schema governs which filename. Two-speaker deliveries only, which is
# every Open Yap 1K archive. The role-named `agent_*` / `caller_*` files that
# scripted deliveries ship carry a different meta shape, and the schemas here
# would reject every one of them; they are reported as uncovered instead.
SPEAKER_STEMS = ("speaker_a", "speaker_b")


def load(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text())


def schema_for(path: Path) -> tuple[str, dict] | None:
    name = path.name
    if name == "manifest.json":
        return "manifest", load("manifest.schema.json")
    if name == "pair_sessions.json":
        return "pair sessions", load("pair-sessions.schema.json")
    if name == "bleed.json":
        return "bleed", load("bleed.schema.json")
    if name == "meta.json":
        return "conversation", load("conversation.schema.json")
    for stem in SPEAKER_STEMS:
        if name == f"{stem}_meta.json":
            return "speaker", load("speaker.schema.json")
        if name == f"{stem}_transcript.json":
            return "transcript", load("transcript.schema.json")
        if name == f"{stem}_dnsmos.json":
            return "dnsmos", load("dnsmos.schema.json")
        if name == f"{stem}_signal_metrics.json":
            return "signal metrics", load("signal-metrics.schema.json")
        if name == f"{stem}_alignment.json":
            return "word alignment", load("word-alignment.schema.json")
        if name == f"{stem}_events.json":
            return "audio events", load("audio-events.schema.json")
    return None


def alignment_problems(path: Path, document: object) -> list[str]:
    """An alignment is valid only for the transcript beside it, word for word."""
    if not isinstance(document, dict):
        return []
    transcript = path.with_name(path.name.replace("_alignment.json", "_transcript.json"))
    if not transcript.exists():
        return [f"no {transcript.name} beside it"]
    if hashlib.sha256(transcript.read_bytes()).hexdigest() != document.get("transcript_sha256"):
        return [f"transcript_sha256 does not match {transcript.name}"]
    try:
        parsed = json.loads(transcript.read_text())
    except ValueError:
        return []
    words = parsed.get("words") if isinstance(parsed, dict) else None
    aligned = document.get("words")
    if isinstance(words, list) and isinstance(aligned, list) and len(words) != len(aligned):
        return [f"{len(aligned)} words, but {transcript.name} has {len(words)}"]
    return []


def audio_events_problems(path: Path, document: object) -> list[str]:
    """Events belong to the transcript beside them, in order, and the summary counts them."""
    if not isinstance(document, dict):
        return []
    transcript = path.with_name(path.name.replace("_events.json", "_transcript.json"))
    if not transcript.exists():
        return [f"no {transcript.name} beside it"]
    if hashlib.sha256(transcript.read_bytes()).hexdigest() != document.get("transcript_sha256"):
        return [f"transcript_sha256 does not match {transcript.name}"]
    events = document.get("events")
    summary = document.get("summary")
    if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
        return []
    problems = []
    try:
        if any(e["start"] > e["end"] for e in events):
            problems.append("an event ends before it starts")
        # Trimmed bounds lie on a 10 ms frame grid, so they can reach one frame past the tagger's span.
        if any(e["start"] < e["tagger_start"] - 0.0101 or e["end"] > e["tagger_end"] + 0.0101 for e in events):
            problems.append("an event lies outside the tagger's span")
        if [e["start"] for e in events] != sorted(e["start"] for e in events):
            problems.append("events are not in order of start")
        if any(e["long_span"] != (e["end"] - e["start"] > 5) for e in events):
            problems.append("long_span does not match an event's length")
    except (KeyError, TypeError):
        return problems
    if isinstance(summary, dict):
        counts = {kind: sum(1 for e in events if e.get("type") == kind) for kind in ("laughter", "cough", "throat_clear")}
        if summary.get("events") != len(events) or summary.get("by_type") != counts:
            problems.append("summary does not count the events")
        if summary.get("long_spans") != sum(1 for e in events if e.get("long_span") is True):
            problems.append("summary.long_spans does not count the long spans")
        dropped = summary.get("dropped")
        if isinstance(dropped, dict) and summary.get("tagger_events") != len(events) + sum(
            n for n in dropped.values() if isinstance(n, int)
        ):
            problems.append("summary.tagger_events is not the events kept plus the events dropped")
    return problems


def signal_metrics_problems(document: object) -> list[str]:
    if not isinstance(document, dict):
        return []
    count = document.get("measurement_count")
    if not isinstance(count, int) or isinstance(count, bool):
        return []

    problems = []
    for field in ("snr_db", "noise_floor_dbfs", "clipping_pct"):
        values = document.get(field)
        if isinstance(values, list) and len(values) != count:
            problems.append(
                f"measurement_count is {count} but {field} has {len(values)} entries"
            )

    duration = document.get("duration_seconds")
    step = document.get("step_seconds")
    numbers = (int, float)
    if (
        isinstance(duration, numbers)
        and not isinstance(duration, bool)
        and isinstance(step, numbers)
        and not isinstance(step, bool)
        and math.isfinite(duration)
        and math.isfinite(step)
        and duration > 0
        and step > 0
    ):
        expected = math.ceil(duration / step)
        if count != expected:
            problems.append(
                f"measurement_count is {count} but duration_seconds requires {expected} entries"
            )
    return problems


def conversation_problems(document: object) -> list[str]:
    """`recorded_at` is the UTC date of `recorded_at_utc`."""
    if not isinstance(document, dict):
        return []
    date, start = document.get("recorded_at"), document.get("recorded_at_utc")
    if isinstance(start, str) and start[:10] != date:
        return [f"recorded_at {date} is not the date of recorded_at_utc {start}"]
    return []


INDEX_FILES = ("pair_sessions.json", "bleed.json")


def missing_index_files(conversations: Path) -> list[str]:
    """Every layout-18 archive carries its session numbers and bleed flags beside the manifest."""
    return [f"missing conversations/{name}" for name in INDEX_FILES if not (conversations / name).is_file()]


def bleed_problems(conversations: Path, document: object) -> list[str]:
    """One entry per conversation and per track, a level only on a bleeding track."""
    if not isinstance(document, dict):
        return []
    folders = {p.name for p in conversations.iterdir() if p.is_dir()}
    problems = [f"no entry for {name}" for name in sorted(folders - document.keys())]
    problems += [f"{name} is not a conversation in this archive" for name in sorted(document.keys() - folders)]
    for name in sorted(folders & document.keys()):
        entry = document[name]
        if not isinstance(entry, dict) or not isinstance(entry.get("tracks"), dict):
            continue
        tracks = entry["tracks"]
        stems = {stem for stem in SPEAKER_STEMS if (conversations / name / f"{stem}_meta.json").exists()}
        if set(tracks) != stems:
            problems.append(f"{name}: tracks {sorted(tracks)} are not the tracks {sorted(stems)}")
        verdicts = []
        for stem, track in sorted(tracks.items()):
            if not isinstance(track, dict):
                continue
            verdicts.append(track.get("bleed"))
            if (track.get("bleed") == "yes") != (track.get("level_db") is not None):
                problems.append(f"{name}: {stem} level_db must be set exactly when bleed is yes")
        overall = "yes" if "yes" in verdicts else "no" if verdicts and all(v == "no" for v in verdicts) else "unknown"
        if entry.get("bleed") != overall:
            problems.append(f"{name}: bleed is {entry.get('bleed')} but its tracks give {overall}")
    return problems


def pair_session_problems(conversations: Path, document: object) -> list[str]:
    """Each pair's conversations are numbered 1..n, once each, in date order."""
    if not isinstance(document, dict):
        return []
    folders = {p.name for p in conversations.iterdir() if p.is_dir()}
    problems = [f"no entry for {name}" for name in sorted(folders - document.keys())]
    problems += [f"{name} is not a conversation in this archive" for name in sorted(document.keys() - folders)]
    pairs: dict[tuple[str, ...], list[tuple[int, int, str, str]]] = {}
    for name in sorted(folders & document.keys()):
        entry = document[name]
        try:
            meta = json.loads((conversations / name / "meta.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(entry, dict) or not isinstance(meta, dict):
            continue
        index, count = entry.get("pair_session_index"), entry.get("pair_session_count")
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (index, count)):
            continue
        speakers = tuple(sorted(str(meta.get(key)) for key in ("speaker_a_id", "speaker_b_id")))
        pairs.setdefault(speakers, []).append((index, count, str(meta.get("recorded_at") or ""), name))
    for sessions in pairs.values():
        sessions.sort()
        names = ", ".join(name for *_, name in sessions)
        if [index for index, *_ in sessions] != list(range(1, len(sessions) + 1)):
            problems.append(f"pair_session_index is not 1..{len(sessions)} for {names}")
        if any(count != len(sessions) for _, count, *_ in sessions):
            problems.append(f"pair_session_count is not {len(sessions)} for {names}")
        dates = [date for _, _, date, _ in sessions if date]
        if dates != sorted(dates):
            problems.append(f"pair_session_index runs against recorded_at for {names}")
    return problems


def verification_problems(root: Path) -> list[str]:
    record = root / "conversations" / "verification.json"
    dataset = json.loads((root / "conversations" / "manifest.json").read_text())
    if not isinstance(dataset, dict):
        return ["dataset manifest is not an object"]
    measurement_version = dataset.get("measurement_schema_version", 0)
    if not isinstance(measurement_version, int) or isinstance(measurement_version, bool) or measurement_version < 0:
        return ["invalid measurement_schema_version in dataset manifest"]
    if not record.exists():
        needs_proof = dataset.get("dataset_version") == "2.0" or measurement_version >= 4
        return ["missing conversations/verification.json"] if needs_proof else []
    proof = json.loads(record.read_text())
    if not isinstance(proof, dict):
        return ["verification record is not an object"]
    if proof.get("version") != 1 or proof.get("measurement_schema_version") != dataset.get("measurement_schema_version"):
        return ["verification version differs from the dataset manifest"]
    files = proof.get("files")
    if not isinstance(files, dict) or not files:
        return ["verification record has no files"]
    problems = []
    for name, expected in files.items():
        if not isinstance(expected, dict):
            problems.append(f"invalid verification entry: {name}")
            continue
        sha256 = expected.get("sha256")
        byte_length = expected.get("byteLength")
        if (
            not isinstance(sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", sha256)
            or not isinstance(byte_length, int)
            or isinstance(byte_length, bool)
            or byte_length < 0
        ):
            problems.append(f"invalid verification entry: {name}")
            continue
        relative = Path(name)
        filename = root / relative
        if relative.is_absolute() or ".." in relative.parts or not filename.resolve().is_relative_to(root.resolve()):
            problems.append(f"invalid verification path: {name}")
            continue
        if not filename.is_file() or filename.is_symlink():
            problems.append(f"missing or linked file: {name}")
            continue
        digest = hashlib.sha256()
        length = 0
        with filename.open("rb") as source:
            while block := source.read(1024 * 1024):
                digest.update(block)
                length += len(block)
        if digest.hexdigest() != sha256 or length != byte_length:
            problems.append(f"changed file: {name}")
    for filename in (root / "conversations").rglob("*"):
        if filename.is_file() and filename != record and filename.relative_to(root).as_posix() not in files:
            problems.append(f"unverified file: {filename.relative_to(root)}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="an extracted archive directory")
    args = parser.parse_args()

    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        print("jsonschema is missing. Run: pip install -r tools/requirements.txt")
        return 1

    root = args.archive
    if not root.is_dir():
        print(f"{root} is not a directory")
        return 1

    conversations = root / "conversations"
    if not conversations.is_dir():
        print(f"expected {conversations} — is this the extracted archive root?")
        return 1

    problems: list[str] = []
    checked = 0

    problems.extend(missing_index_files(conversations))
    try:
        problems.extend(verification_problems(root))
    except (OSError, ValueError, TypeError) as error:
        problems.append(f"invalid verification record: {error}")

    for path in sorted(conversations.rglob("*.json")):
        if path == conversations / "verification.json":
            continue
        match = schema_for(path)
        if match is None:
            problems.append(f"{path.relative_to(root)}: no schema covers this filename")
            continue
        kind, schema = match
        try:
            document = json.loads(path.read_text())
        except json.JSONDecodeError as err:
            problems.append(f"{path.relative_to(root)}: not valid JSON ({err})")
            continue
        for error in Draft202012Validator(schema).iter_errors(document):
            where = ".".join(str(p) for p in error.absolute_path) or "(root)"
            problems.append(f"{path.relative_to(root)}: {where}: {error.message}")
        if kind == "signal metrics":
            for problem in signal_metrics_problems(document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        if kind == "word alignment":
            for problem in alignment_problems(path, document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        if kind == "audio events":
            for problem in audio_events_problems(path, document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        if kind == "conversation":
            for problem in conversation_problems(document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        if kind == "pair sessions":
            for problem in pair_session_problems(conversations, document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        if kind == "bleed":
            for problem in bleed_problems(conversations, document):
                problems.append(f"{path.relative_to(root)}: (root): {problem}")
        checked += 1

    # Measurement files are absent when a track was not measured, which is
    # valid. A missing meta or transcript is not.
    required = (
        "meta.json",
        *(f"{stem}_meta.json" for stem in SPEAKER_STEMS),
        *(f"{stem}_transcript.json" for stem in SPEAKER_STEMS),
    )
    for folder in sorted(p for p in conversations.iterdir() if p.is_dir()):
        for name in required:
            if not (folder / name).exists():
                problems.append(f"{folder.relative_to(root)}: missing {name}")

    print(f"checked {checked} JSON files in {root}")
    if not problems:
        print("no problems found")
        return 0

    print(f"\n{len(problems)} problems:\n")
    for problem in problems:
        print(f"  {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
