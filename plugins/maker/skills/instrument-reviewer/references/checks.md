# Follow the material and the sound

Choose checks that could change the build decision. Report omissions rather than filling categories with generic advice.

## Stock, process and assembly

- Reconcile purchase quantities → rough blanks → accepted parts → installed components. Separate spares, stock states, subassembly examples and size configurations. Check kerf, end waste, rolling allowance, bending length, grain, glue or drying time, tooling access and machine capacity. A bounding box on a bent part rarely represents stock dimensions.
- Trace workholding from raw stock through every flip, cut, clamp and release. Reconstruct the missing intermediate with reference surfaces and coordinate transforms. Sweep the **whole moving envelope** including guides, clamps, hardware and cutter reach. If computing only a few stations, call them samples. A single negative clearance can disprove a path. Positive samples alone cannot prove continuous clearance.
- For a sliding fit, compute minimum available space minus maximum occupied space. Include coating, swelling and runout where relevant. For parallel round holes, compare axis offset with half the diameter difference for a fixed centered fastener. A floating fastener can use play on both sides. Measure angle and engagement depth on skewed axes.
- Check fastener access, load path into thin material and seams, edge distance, adjustment range, replacement, tuning and disassembly. Separate static clearance from loaded behavior. Ask for the load case, material state and test method behind strength claims. Do not infer a safe load or speed from nominal geometry.
- Verify that setup drawings identify datums, handedness and part variants. Check full-size templates against a scale bar, units and printer scaling. Look for missing external files, unreferenced parts, contradictory step order and incomplete instructions.
- For a native parametric claim, inspect feature history, equations and mates. On a disposable copy when authorized, change one driving parameter, rebuild all relevant configurations, check dependent tooling and drawings, then restore and compare. With only STEP, leave native editability unverified.

## Instrument behavior

Identify the vibrating element, supports, exciter, resonator and coupling. Check the physical assumptions and units before comparing a prediction with the desired pitch or tone. Record reference pitch and test conditions when relevant.

| Family | Independent check | Evidence to request or measure |
|---|---|---|
| Membranes | Separate head seat, shell, flesh ring and tension hardware dimensions. Follow the head through mounting, drying and adjustment. | Head thickness and condition, seating, tension range, rim height and near-lug tap variation. Shell diameter alone cannot determine pitch. |
| Wind | Distinguish edge, reed or lip excitation, open and closed ends, bore shape and tone-hole vents. Check effective length assumptions and fingering reach. | Bore stations, temperature, breath or embouchure conditions, note errors and tuning allowance. |
| Strings | Check speaking length and tension using actual linear density. For an ideal string T = (2Lf)²μ in SI units. Resolve force directions at bridges and anchors separately. | Scale, string specification, action, break angle, movement under tune and joint condition. |
| Bars and tongues | Check support locations, grain or rolling direction, thickness distribution, coupled resonances and clearance under vibration. | Blank dimensions, tuning cuts, fundamental and partials, support and strike positions. |

For a first article, name a control, the variable to change, the observation that would invalidate the design and the condition for stopping. Use prior maker build logs only when variant and construction match.

## New hazards on revision

Review every changed or added part as new before replaying prior findings. Inspect connecting parts, every size, transitions between operations and the complete assembly. Recheck swept clearances including weld beads, tool access, adjustment extremes and operator position. Look for risks introduced by the fix itself.

Challenge the proposed load. Trace it from player or assembly input through attachments to supports. Compare intended use with plausible uneven tension, over-tightening, impact and handling. Identify what physically limits adjustment, what fails first and what the operator is exposed to. Check stability against tipping in use and during assembly with actual support footprints and mass distribution. Record unknown limits and require qualified review for consequential loads.
