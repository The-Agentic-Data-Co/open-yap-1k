"""Word timings for one speaker: forced-aligned where available, the
transcript's own timings otherwise.

    python examples/word_timings.py /path/to/conversations/conv_<id> a
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def word_timings(conversation: Path, seat: str) -> list[dict]:
    transcript_path = conversation / f"speaker_{seat}_transcript.json"
    transcript = json.loads(transcript_path.read_text())
    alignment_path = conversation / f"speaker_{seat}_alignment.json"
    if not alignment_path.exists():
        return [{"word": w["word"], "start": w["start"], "end": w["end"], "timing": "transcript", "phones": []}
                for w in transcript["words"]]
    alignment = json.loads(alignment_path.read_text())

    # An alignment belongs to one exact transcript. If the transcript was
    # re-delivered with edits, the indices no longer line up.
    digest = hashlib.sha256(transcript_path.read_bytes()).hexdigest()
    if digest != alignment["transcript_sha256"]:
        raise ValueError(f"{alignment['conversation_id']} {seat}: alignment is for a different transcript")

    timings = []
    for source, aligned in zip(transcript["words"], alignment["words"], strict=True):
        if aligned["aligned"]:
            timings.append({"word": source["word"], "start": aligned["start"], "end": aligned["end"],
                            "timing": "aligned", "phones": aligned["phones"]})
        else:
            timings.append({"word": source["word"], "start": source["start"], "end": source["end"],
                            "timing": "transcript", "phones": []})
    return timings


def main() -> None:
    conversation, seat = Path(sys.argv[1]), sys.argv[2]
    timings = word_timings(conversation, seat)
    aligned = sum(t["timing"] == "aligned" for t in timings)
    print(f"{len(timings)} words, {aligned} with aligned timings")
    for t in timings[:10]:
        phones = " ".join(p["phone"] for p in t["phones"])
        start, end = (f"{v:8.3f}" if v is not None else f"{'-':>8}" for v in (t["start"], t["end"]))
        print(f"{start} {end}  {t['timing']:<10} {t['word']:<16} {phones}")


if __name__ == "__main__":
    main()
