# Controlled comparisons

Run from the skill folder with Python 3.11+. Copy the input JSON and change measured properties or dimensions. The first option sets the reference. Keep the original, version the new inputs and report the source of each change. CSV uses a separate row per quantity.

```sh
python scripts/compare.py --study assets/study.json
python scripts/compare.py --flute fired-dimension-targets.csv --speed 344.2
```

- **Bars.** Fix dimensions, grain, support and moisture. The example interprets fir as Douglas-fir and aromatic cedar as eastern redcedar. Density and elastic modulus are indicative values from the linked Wood Database entries in the JSON. Compute mass from density times volume and flexural rigidity EI with I = width × depth³ / 12. For uniform slender bars with identical boundary conditions compare frequency ratios using √(E/ρ) relative to the reference. Repeat using measured blank mass and tap response. Compare several blanks per species and record decay and partials before retuning to equal pitch. Avoid extrapolating to a glued shell.
- **Strings.** For ideal plain cylindrical strings, μ = ρπd²/4 and T = (2Lf)²μ. Compare fixed scale, pitch and gauge, then solve for a new diameter at reference tension. For wound strings use actual linear mass. Verify manufacturer data, bridge forces and structural compatibility separately. These are hypothetical comparisons.
- **Rings.** Hold mean diameter and solid round section constant. Use I = πd⁴/64 and centerline circumference for volume. EI is a section property. Compare alloy, joining, local loads and ovalization independently. Repeat at equal EI by scaling diameter as (E₁/E₂)^(1/4), then recheck hardware fit.
- **Joints.** Use [paired coupon records](../assets/joints.csv) for bolts versus dowels. Define whether the connection depends on friction, bearing, adhesive or withdrawal. Pair specimens from adjacent stock. Control grain, conditioning, joint envelope, fixture and load direction. Document preload, cure, clearance and edge distance. Define slip, permanent set and damage criteria in advance. Use repeated matched pairs and compare spread, failure modes, repairability and cycle effects. Without test data or a justified joint model, leave capacity unknown.
- **Flute.** CSV needs instrument_id, fundamental_hz, sounding_length_embouchure_to_foot_fired_in and end_correction_total_in. Estimate f = c/(2L) using sounding length plus end correction in metres. Error is 1200 log₂(f/target). Perturb length by +1 mm with fixed correction. Check actual shrinkage, bore, temperature, embouchure and repeatability with a player. The arithmetic checks internal consistency only.
- **Drums.** Compare matched shell geometry and head condition at measured tension. Weigh the shell, measure deflection and record tap spectra and decay with the same supports and microphone. Isolate head changes from wood changes.
