# Changelog

## 1.1

The same 1,602 conversations, with six changes to the full corpus archive.
The archive layout is revision 18.

- Each transcript can come with `speaker_<a|b>_alignment.json`, forced-aligned
  word and phone timings for that exact transcript. See
  `docs/word-alignment.md`. A track ships without one when no alignment matches
  its transcript.
- Each transcript can come with `speaker_<a|b>_events.json`, the speaker's own
  laughter, coughs and throat clearing with start and end times. See
  `docs/audio-events.md`. Transcripts are unchanged: every entry is still
  `word` or `filler`.
- `relationship` is `strangers` for the 101 conversations named in the
  2026-12-04 relationship correction below.
- `meta.json` adds `recorded_at_utc`, the recording start in UTC to the second
  (`YYYY-MM-DDTHH:MM:SSZ`). `recorded_at` keeps the UTC date.
- `conversations/pair_sessions.json` numbers each pair's conversations 1..n
  in recording order (`pair_session_index`, `pair_session_count`).
- `conversations/bleed.json` says for each conversation, and each of its
  tracks, whether the track carries the other speaker's voice: `yes` at 3 or
  more delay-consistent waveform matches, `no` below that with at least 10
  stretches checked, otherwise `unknown`. 793 conversations are `yes`, 786
  `no` and 23 `unknown`. See `docs/bleed.md`.

The free sample on the Hugging Face Hub does not carry alignment, events or bleed files.

## 2026-12-04 relationship correction

The dataset card said every speaker pair was friends or family who chose each
other. Most are, but some speakers found their partner through other speakers
and met for the first time on the call. 101 v1.0 conversations reported as
`friends` (79), `colleagues` (21) or `family` (1) show such a first meeting in
their transcripts, judged independently by two language models. From the next
release, `relationship` is `strangers` for them. The v1.0 files keep the
reported label, and no audio or transcript changed.

## 2026-12-04 documentation correction

The dataset card, datasheet, schema notes and release page said the
transcripts tag laughter, coughs and noise. They do not. Every v1.0
transcript entry is typed `word` (9,907,296) or `filler` (52,331). The
schema keeps `laugh`, `cough` and `noise` reserved for future versions.
No data changed.

## 2026-10-21 measurement update

Effective bandwidth uses the frequency below which 99.99% of measured speech energy lies.

Metadata and corpus statistics now come from verified audio deliveries.
The selected conversations and decoded audio remain unchanged.

## 1.0

First release.

Contents: the datasheet, the field schema, the corpus statistics, the
measurement method, the data use agreement, and the tools.

The audio is not in this repository. The free sample is on the Hugging Face
Hub; the full corpus is by request.
