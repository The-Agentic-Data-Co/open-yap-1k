# Audio events

A companion layer that marks each speaker's own laughter, coughs and throat
clearing, with start and end times. It sits next to the transcripts and changes
nothing in them: transcript entries are still typed `word` or `filler`. From
version 1.1 the full corpus archive carries one file per transcript. A track
has no file when no events file matches the transcript it ships with. The free
sample on the Hub does not carry these files.

```
conversations/conv_<id>/speaker_a_events.json
conversations/conv_<id>/speaker_b_events.json
```

Schema: [`data/schema/audio-events.schema.json`](../data/schema/audio-events.schema.json).

## Why it exists

Laughter, coughs and throat clearing are part of a conversation, and the
transcripts do not mark them. A model trained on a track can still hear them,
and without a label it has to learn them as speech or as nothing.

## What is in a file

| Field | Meaning |
|---|---|
| `type` | `laughter`, `cough` or `throat_clear` |
| `detail` | the tagger's own label, such as `laughs`, `chuckles`, `coughs` or `clears throat` |
| `start`, `end` | seconds on the delivered audio's clock, trimmed to where the track is loud enough to hold a sound, on a 10 ms grid |
| `tagger_start`, `tagger_end` | the span as the tagger returned it |
| `overlaps_speech` | the event overlaps a transcript entry of the same speaker, for example laughing while talking |
| `long_span` | the trimmed span is longer than 5 seconds, so where the sound sits inside it is uncertain |

Events are in order of `start`. Each file also names the transcript it belongs
to by SHA-256 (`transcript_sha256`), the tagger and its settings, and a
`summary`: the events kept by type, and how many of the tagger's marks were
dropped and why.

## How it is made

1. Each speaker's track is sent on its own to ElevenLabs Scribe (`scribe_v2`),
   at 16 kHz, downsampled from the same master as the delivered audio, with
   sound tagging on, English and seed 1.
2. Only laughter (laughs, laughing, chuckles, giggles), coughs and throat
   clearing are kept. The tagger also marks sighs, breaths, sniffs, unclear
   speech and environmental sounds. A pilot found those too rare or too
   unreliable to ship, so they are dropped (`dropped.other_sound`).
3. Each track is recorded on its own microphone, but a partner's laugh can
   still leak into it, and the tagger marks it there too. An event is dropped
   as the partner's (`dropped.partner`) when the partner's track carries the
   same type within 300 ms and is at least 6 dB louder over the span, each
   track measured against its own median speech level.
4. The tagger's span runs from the end of the previous word to the start of the
   next. It is trimmed to the first and last 10 ms frame inside it that is at
   least 10 dB above the track's noise floor (the 10th percentile of its
   frames). A span with no such frame is dropped (`dropped.no_energy`).

## Limits

- No human-labelled reference exists for this corpus, so this release states
  no precision or recall.
- Breaths, sighs, sniffs and background sounds are not marked, and a laugh or
  cough the tagger missed is not either. A stretch with no event is not
  silence.
- Timing is coarse. After trimming, an end usually falls within half a second
  of the sound. A span next to the speaker's own speech or the partner's voice
  can keep that sound inside it. `long_span` marks the spans where this is
  most likely.
- The partner rule needs the tagger to have marked the partner's laugh on the
  partner's track. A leaked laugh the partner's track does not carry stays in.
  Two people laughing at once keep the laugh on whichever track is louder
  against its own speech, and on both when neither is 6 dB louder.
- The tagger reads each track on its own and was not trained on this corpus.

## Measured on this release

All 1,602 conversations, both speakers: 3,204 files, about 2,000 hours of audio.

| | |
|---|--:|
| Tracks with at least one event | 2,997 |
| Sounds the tagger marked | 106,144 |
| Kept: `laughter` | 69,621 |
| Kept: `cough` | 1,215 |
| Kept: `throat_clear` | 3,505 |
| Dropped as the partner's | 18,105 |
| Dropped as another kind of sound | 13,345 |
| Dropped with no energy | 353 |
| Kept events with `long_span` | 17,645 (23.7%) |
| Kept events with `overlaps_speech` | 58,521 (78.7%) |
| Median trimmed length: laughter, cough, throat clearing | 1.84 s, 2.94 s, 2.44 s |

A 20-conversation pilot checked the tags against the audio, without human
labels. An independent sound classifier (YAMNet) found 40 clear laughs on a
speaker's own track; 92% of them fall inside a laughter event. It confirmed 78%
of cough events, against 0% of random windows of the same length. Inside a
trimmed laughter span, 13% of 10 ms frames are voiced, against 51% in the same
speakers' words, and the median pitch is 213 Hz against 146 Hz: the breathy,
high-pitched profile of laughter, not speech. Before trimming, the tagger's
spans start a median 0.45 s before the sound. Each figure comes from that
sample only.
