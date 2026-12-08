# bench/

NaijaOCR-Bench: corpus, loader, scoring script, leaderboard.

## What belongs here

The dataset card, the loader, the scoring script and the leaderboard definition for the
benchmark described in plan section 7. Scoring covers exact match per field, row-level F1,
sheet-level completeness, arithmetic-detection precision and recall, and a calibration score
for confidence. Distinct splits are dev, test and adversarial, and the private test split is
held out for honest ranking.

## What is deliberately not here yet

Nothing. This directory is empty apart from this README. No corpus, no labels, no loader, no
scoring code and no leaderboard. Corpus acquisition waits on the legal check in plan section 8,
which requires IReV terms to be confirmed before any bulk download.

## Rules that apply when code lands here

Publish annotations and hashes rather than personal data. No voter names and no images of
individuals. Adversarial sheets are labelled by transformation, never by accusation. No single
headline accuracy number; per-field and per-quality-band tables instead.

## Owner

Pierce.
