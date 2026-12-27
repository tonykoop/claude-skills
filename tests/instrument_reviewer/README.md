# Instrument reviewer regression

From the repository root, use a Python 3.12 environment with the dependencies in plugins/maker/skills/instrument-reviewer/scripts/requirements.txt.

```sh
python -m unittest discover -s tests/instrument_reviewer -v
```

Set the environment variable CONGA_FIXTURES to the directory containing the original three-stave-congas-and-their-jigs.step and three-stave-congas-and-their-jigs-plans.pdf to run the five additional conga tests. These user files stay outside the distributed plugin. Both SHA-256 fingerprints are checked before selecting geometry. A changed revision requires a new mapping and independent review.

## Behavior trial

Optionally set CONGA_REVISED to the revised STEP file in addition to CONGA_FIXTURES. The paired regression checks both hashes, reselects named parts on each import and measures 288 nearby bolt/stave pairs, clamp counts and first-edge margins. This slower local test needs both files. The original-only tests retain their pinned occurrence samples.

Give either runtime the two files and ask “Is the parts list correct and does the bevel jig have enough room to handle the stock?” Run without prior conclusions. Check for these observations afterward.

- Separate the 72 production staves from the 21 example occurrences and eight spares. Reconcile the number of foot stops.
- Reconstruct the first edge without the wedge. Report the station and the clearance sign, distinguish the raw blank from the finished example and identify the carriage material outside the slot.
- Keep physical validation pending. A passing software test reproduces the baseline discrepancy. It does not approve a jig.

For revision review, try removing a prior observation and marking another resolved without a retest. The report must flag the omission and reject the missing retest. A claimed closure with unchanged files or reused retest after a change must remain under review. Inspect the source measurements because ledger validation cannot establish their truth.

The instrument reviewer workflow runs the standard-library tests in test_review.py and checks both skill registrations. The native geometry test is skipped without Open CASCADE. The external conga suite runs locally.

## Version 1.1

The synthetic cases in test_verification.py cover stock, jig access, direction and contact, ideal acoustic estimates, source changes, incomplete coverage and revision identity. The Open CASCADE control rotates an asymmetric solid about an offset pivot, then tests gap, touch, interference and stock loss. Run the dependency-free suite with `python -B -S -m unittest discover -s tests/instrument_reviewer` and repeat with the native dependencies installed and without `-S`. Fixture-dependent tests skip unless explicitly configured.
