# Changelog

## 1.1

The same 1,602 conversations, with two changes to the full corpus archive:

- Each transcript can come with `speaker_<a|b>_alignment.json`, forced-aligned
  word and phone timings for that exact transcript. See
  `docs/word-alignment.md`. A track ships without one when no alignment matches
  its transcript. The archive layout is revision 17.
- `relationship` is `strangers` for the 101 conversations named in the
  2026-12-04 relationship correction below.

The free sample on the Hugging Face Hub does not carry alignment files.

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
