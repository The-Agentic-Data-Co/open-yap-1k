# Word alignment

A companion layer of word and phone timings, produced by forced alignment. It
sits next to the transcripts and changes nothing in them. From version 1.1 the
full corpus archive carries one file per transcript. A track has no file when
no alignment matches the transcript it ships with. The free sample on the Hub
does not carry these files.

```
conversations/conv_<id>/speaker_a_alignment.json
conversations/conv_<id>/speaker_b_alignment.json
```

Schema: [`data/schema/word-alignment.schema.json`](../data/schema/word-alignment.schema.json).
Example: [`examples/word_timings.py`](../examples/word_timings.py).

## Why it exists

The word timings in `speaker_<a|b>_transcript.json` come from the ASR model
(Deepgram Nova-3). They sit on a coarse grid, and the model stretches a word
over the silence after it, so 85% of consecutive words touch with no gap at
all. A short pause between two words is usually inside one of them.

The alignment layer places each word against the audio itself, and adds the
phones inside it. Use it as the default. Use the transcript's own timing for
any word the alignment layer marks `aligned: false`.

## What is in a file

`words[i]` is transcript `words[i]`, in the same order. The `index` and `word`
fields repeat the transcript's so a join can be checked.

| Field | Meaning |
|---|---|
| `aligned` | `true` when `start`, `end` and `phones` come from the aligner |
| `start`, `end` | seconds on the delivered audio's clock; `null` when not aligned |
| `phones` | `{ phone, start, end }` in order; empty when not aligned |
| `reason` | why a word has no aligned timing (below) |

Each file also names the transcript it belongs to by SHA-256
(`transcript_sha256`), the aligner and the exact models used, a per-track
`summary`, and the `utterances` the aligner was given, with MFA's fit scores
for each.

A word has no aligned timing for one of these reasons:

| `reason` | Meaning |
|---|---|
| `non_speech` | the transcript marks it as a sound, not a word |
| `no_source_timing` | the transcript gives it no start or end |
| `no_speakable_text` | nothing to pronounce: a redaction placeholder such as `[PHONE_NUMBER_1]`, or punctuation only |
| `utterance_not_aligned` | the aligner found no path through the audio for it |
| `token_mismatch` | the aligner's output could not be matched back to the transcript word |
| `source_timing_disagreement` | the aligner placed it, but more than 500 ms outside the transcript's own interval for it |

## How it is made

The aligner is the [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/)
3.4.5 with its `english_mfa` acoustic model and the `english_us_mfa`
pronunciation dictionary. Words the dictionary lacks get a pronunciation from
the `english_us_mfa` G2P model. Phone labels follow that dictionary's phone set,
which is IPA-based. Each file records the model files' SHA-256.

1. The aligner reads each speaker's track at 16 kHz, downsampled from the
   delivered 48 kHz track's master. The delivered audio is untouched.
2. Each track is cut into utterances of up to 10 seconds, using the
   transcript's own timing: at gaps of 300 ms or more, around words that cannot
   be aligned, and at the best boundary inside longer stretches. Each utterance
   is padded by up to 250 ms into the silence around it.
3. The aligner adapts its acoustic model to each speaker's track before the
   final alignment.
4. An utterance fails when the aligner cannot align it, or when any of its
   words lands more than 500 ms outside the transcript's interval for that word.
   The ASR's intervals are wide, since they absorb the silence after a word, so a
   word that falls outside one by that much is almost always misplaced. A failed
   utterance is cut into pieces of up to 4 seconds and aligned again; `pass`
   says which pass an utterance comes from.

## Limits

- Boundaries lie on a 10 ms grid, the aligner's frame step. That is a grid,
  not a measured accuracy. No human-labelled reference exists for this corpus,
  so this release states no boundary error.
- The aligner can only place the words in the transcript. Where the ASR missed
  or misheard a word, the words around it can absorb that speech.
- A word at the edge of an utterance can run on into a breath, a laugh or
  background sound before or after it, up to the padding.
- Pauses shorter than about 30 ms cannot appear, since a silence needs at least
  three frames.
- Each track is aligned on its own. The partner's voice leaking into a track
  can be taken for speech.
- Some tracks are noise-gated, with stretches of digital silence. Rarely, the
  aligner puts a short word inside one; in the pilot this happened to 2 words
  in 122,000.
- The dictionary and G2P model are US English. Speakers of other varieties get
  US pronunciations as their starting point, so phone labels describe the
  expected pronunciation, not a phonetic transcription of what was said.
- The 500 ms check against the ASR timing catches large misplacements, not
  small ones.

## Measured on this release

All 1,602 conversations, both speakers: 3,204 files.

| | |
|---|--:|
| Transcript words | 9,959,627 |
| Words given to the aligner | 9,959,103 |
| Words with aligned timing | 9,903,427 (99.44%) |
| `source_timing_disagreement` | 49,114 |
| `utterance_not_aligned` | 6,496 |
| `token_mismatch` | 66 |
| `no_speakable_text` | 524 |
| Utterances aligned in the second pass | 32,378 of 1,111,907 |
| Track coverage, lowest | 83.4% |
| Track coverage, 1st percentile | 95.7% |
| Track coverage, median | 99.8% |

Between consecutive aligned words there are 318,360 gaps of 100 to 250 ms. In
274,632 of them, the transcript's own timing shows a gap under 100 ms.

In a 21-conversation pilot, the audio in these recovered gaps was a median of
about 18 dB quieter than the edges of the words around them. In 79% of them it
was at least 6 dB quieter. Windows of the same length taken inside words met
that 6 dB mark 2% of the time. That shows the gaps are mostly real drops in
level. It does not measure where the boundaries fall to the millisecond.
