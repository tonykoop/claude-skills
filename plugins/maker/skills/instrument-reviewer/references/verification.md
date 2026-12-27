# Repeatable operation checks

Run from the skill folder. Use only reviewer-authored specifications. Save specs, inputs, transforms, results and their hashes with the review. Standard-library tools need Python 3.10+. STEP operations use the same Open CASCADE dependency as [measurement](measurement.md). JSON commands print to stdout. Exit 2 means invalid input or unavailable calculation. Exit 0 means the computation completed, including when it found a problem.

## Reconstruct operations

Record setup, state of stock, datums, part placement, intended contact, limiting tolerance and release route in order. Compare parts from different files in one coordinate system. Preserve each flip, added strip, dry stack, adhesive allowance and clamp change. Include the full tool, shank, bearing, holder, shoe, hardware, bench and workpiece where relevant. Recheck the swept path and supports after each change. Compare actual geometry with a negative control such as a missing spacer.

```sh
python scripts/operations.py poses.json > fits.json
```

```json
{"models":{"part":"part.step","tool":"jig.step"},
 "steps":[{"id":"withdraw","a":"part:1.2","b":"tool:1.3","intent":"clearance","limit_mm":0.5,
 "poses":[{},{"a":{"move_mm":[0,0,8]}},{"a":{"axis":[0,1,0],"pivot_mm":[0,0,4],"degrees":90,"move_mm":[0,0,8]}}]}]}
```

Model paths are relative to the spec. Select valid single-solid leaf IDs from inspection. Each pose starts afresh from the imported placement. Rotate about the specified world pivot and axis, then translate in world mm. Both a and b may move. Use one step per pair and operation. For repeated parts use distinct instance IDs or model aliases. No automatic registration or interpolation. Add intermediate samples where clearances narrow. A clean sample cannot prove continuous clearance.

- `clearance` flags touching, overlap or a gap below the minimum. `contact` flags common volume or separation beyond the maximum. For compliant, welded or press fits interpret measured gap and common volume against the intended material state. Inspect tiny residuals in section.
- `stock` computes volume of required part A outside available solid B in mm³. Include cleanup in A. Test rough and flipped states. Zero missing volume does not demonstrate kerf allowance, grain or workholding.

## Independent calculations

Run `python scripts/checks.py checks.json` on a nonempty array. Copy the input names below. Use consistent reference faces and keep the assumptions with the spec.

```json
[{"id":"guide","kind":"bore","inputs":{"hole_mm":5,"shaft_mm":4,"offset_mm":0.6}},
 {"id":"support","kind":"loads","inputs":{"origin_mm":[0,0,0],"forces":[{"at_mm":[100,0,0],"N":[0,0,-20],"gap_mm":0.1,"expected":[0,0,1]}]}}]
```

Signed margins are available minus required. A zero has no reserve. Use worst-case inputs, then repeat at nominal conditions.

- stock(available_mm, cuts_mm array, kerf_mm, saw_cuts integer, waste_mm) checks linear consumption. Include end trim and actual cut count. segment(sides, outer_radius_mm, inner_radius_mm, inner_flat_mm, outer_flat_mm) compares a centered regular sector with flat saw faces measured from its axis. Sample each profile station.
- bore(hole_mm, shaft_mm, offset_mm) assumes a fixed shaft and parallel axes. travel(required_mm, available_mm) uses unobstructed travel. fastener(length_mm, stack_mm, engagement_mm, optional depth_mm) uses effective usable thread from the bearing datum. Account for washers, lead, runout, protrusion and blind-bottom reserve first.
- loads returns resultant N and moment N·m about the shared origin using r cross F. Indices start at zero. Optional expected vector tests the direction sign. Supply gap only for a required contact in the state being analyzed. Include reactions before judging equilibrium. Compare supports with actual footprints, distributed loads with resultants, worst uneven loading and full actuator capacity with expected operation. Inspect opening joints, slip, lost restraint, sensitivity to grain, creep, units, mesh convergence and singular stresses. Missing results remain unverified. Give engineering-analysis the load cases, input sources, uncertain ranges, deciding thresholds and invalidating observations.
- string(length_m, frequency_hz, kg_per_m) gives tension for a flexible uniform string. Use measured linear mass for wound strings. Sum one tension per wire and resolve termination forces along tangents.
- membrane(radius_m, tension_N_per_m, kg_per_m2) gives an ideal fixed circular head fundamental under uniform line tension. Use measured seating radius and moisture state.
- column(effective_length_m, speed_m_s, ends) uses open-open or closed-open fundamental. Include temperature and end correction. It cannot determine free-reed pitch or fingered impedance.
- beam(length_m, thickness_m, modulus_Pa, density_kg_m3, support) uses the first bending mode of a slender uniform rectangular cantilever or free-free bar. Use the bending thickness and directional modulus. Check actual support, slots and root compliance. Do not substitute a rectangular model for a tube or shell.

## Revision comparison

Run `python scripts/compare_step.py A.step B.step`. It reports exact byte identity, changes confined to supported single-line export timestamps and occurrence labels, or a need for further inspection. Compare labels for BOM and identity changes even when geometry records agree. Other changes, including reordered entities, require fresh inventories and interface checks. Reidentify by placement and geometry. A renamed export alone cannot close a finding. Retain original IDs and acceptance tests.
