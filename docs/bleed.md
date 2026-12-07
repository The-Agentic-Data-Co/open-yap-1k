# Bleed

Whether each track carries the other speaker's voice. Each speaker records on
their own microphone, but a speaker who is not on headphones can let the
partner's voice out of a loudspeaker and back into their own track. From
version 1.1 the full corpus archive carries one file that answers this, yes or
no, for every track of every conversation. It is metadata, not a time series.
The free sample on the Hub does not carry it.

```
conversations/bleed.json
```

Schema: [`data/schema/bleed.schema.json`](../data/schema/bleed.schema.json).

## What is in the file

One entry per conversation, keyed by `conv_<id>`:

| Field | Meaning |
|---|---|
| `bleed` | `yes` when any track carries the other speaker's voice, `no` when every track was checked and none does, otherwise `unknown` |
| `detector_version` | the version of the detector the tracks were measured with |
| `tracks` | one entry per track, keyed by its file stem (`speaker_a`, `speaker_b`) |

Each track entry:

| Field | Meaning |
|---|---|
| `bleed` | `yes`, `no` or `unknown`, by the rule below |
| `level_db` | how loud the other speaker's voice is in this track: the median level of the matched copy above the track's room noise, in dB. `null` unless `bleed` is `yes` |

## How it is measured

A partner's voice re-recorded into a track is the partner's own waveform,
delayed by the call and filtered by the speaker's loudspeaker or earphones. The
detector cuts the partner's speech into stretches of at most 2 seconds and
cross-correlates each one against the other track, in the speech band
(300–3400 Hz) and again in 1000–3400 Hz for copies that lost their low end. A
stretch is a match when it correlates well above a time-reversed control and
another match within 120 seconds agrees on the delay within 15 ms: a real
acoustic path holds its delay, chance matches land anywhere.

The rule, the detector's own line:

- `yes`: 3 or more matches.
- `no`: fewer than 3 matches, with at least 10 stretches of the other
  speaker's speech checked.
- `unknown`: fewer than 10 stretches checked, too little evidence to call the
  track clean.

`yes` means the other voice is present, not that it is loud: `level_db` says
how loud. The detector reads the same 48 kHz master as the delivered audio.

## Limits

- The detector finds a copy of the other speaker's waveform. Sound from a third
  voice in the room is not a copy and is not reported.
- A match needs the copy to stay at a steady delay. A copy whose delay jumps
  between every stretch can be missed.
- `level_db` is measured against the room noise where the other speaker is
  silent, so it compares the copy with the room, not with the speaker's own
  voice.
