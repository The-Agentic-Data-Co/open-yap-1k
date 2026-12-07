# Archive layout

What a delivered corpus archive contains, once you have requested and
received it.

Layout revision 18. The number counts changes to the tree below: which
files exist, and what each one is named. A delivery carries two other
numbers, and they count different things:

- **Corpus version 1.1**, in the citation. The release itself.
- **`dataset_version`**, inside `manifest.json`. The fields of that one file.

```
conversations/bleed.json
conversations/conv_<id>/meta.json
conversations/conv_<id>/speaker_a.flac
conversations/conv_<id>/speaker_a_alignment.json
conversations/conv_<id>/speaker_a_dnsmos.json
conversations/conv_<id>/speaker_a_events.json
conversations/conv_<id>/speaker_a_meta.json
conversations/conv_<id>/speaker_a_signal_metrics.json
conversations/conv_<id>/speaker_a_transcript.json
conversations/conv_<id>/speaker_b.flac
conversations/conv_<id>/speaker_b_alignment.json
conversations/conv_<id>/speaker_b_dnsmos.json
conversations/conv_<id>/speaker_b_events.json
conversations/conv_<id>/speaker_b_meta.json
conversations/conv_<id>/speaker_b_signal_metrics.json
conversations/conv_<id>/speaker_b_transcript.json
conversations/manifest.json
conversations/pair_sessions.json
conversations/verification.json
```

## How it arrives

A small delivery is one `.tar` file. A larger one is several `.tar` files of
about 2 GB each, plus `SHA256SUMS`. The download command on your Downloads
page fetches them, checks each one against `SHA256SUMS`, and unpacks them
into the single tree above. A delivery to your own bucket is a folder of the
same files, and `_COMPLETE` appears in it last.

## What the names mean

- `conv_<12 hex>` — a stable pseudonymous conversation code. It is the first
  12 hex characters of a SHA-256, so it cannot be reversed, and it does not
  change between deliveries. Incremental downloads stack on it.
- `speaker_a` and `speaker_b` — the two sides, each an isolated mono file.
  There is no mixed track: the separation is the product.
- `*_dnsmos.json` — the background-noise time series. **Absent, not empty,**
  when a track was not scored. An absent file means no measurement exists.
- `*_signal_metrics.json` — one-second SNR, noise-floor, and clipping values.
  It is absent when matching measurements do not exist for the delivered audio.
- `*_alignment.json` — forced-aligned word and phone timings for that exact
  transcript, from corpus version 1.1. Absent when no alignment matches the
  transcript. See [`word-alignment.md`](word-alignment.md).
- `*_events.json` — the speaker's own laughter, coughs and throat clearing,
  with times, from corpus version 1.1. Absent when no events file matches the
  transcript. See [`audio-events.md`](audio-events.md).
- `pair_sessions.json` — for each `conv_<id>`, its `pair_session_index` among
  the archive's conversations between the same two speakers (1 = their first,
  in recording order) and their `pair_session_count`. From corpus version 1.1.
- `bleed.json` — for each `conv_<id>`, whether each track carries the other
  speaker's voice (`yes`, `no` or `unknown`) and how loud it is. From corpus
  version 1.1. See [`bleed.md`](bleed.md).
- `verification.json` accompanies measurement-version-4 archives. It lists SHA-256 hashes
  for delivered files and decoded audio samples. The validator checks file hashes before schemas.

## Audio

48,000 Hz, 16-bit PCM, one channel per file, delivered
un-normalised. Loudness is measured and reported per track rather than
corrected, so the original dynamics survive.

Validate an archive you have received:

```bash
python tools/validate_archive.py /path/to/extracted/archive
```
