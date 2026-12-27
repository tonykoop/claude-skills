# Engineering study notebook

Put a companion study under `analysis/<revision>/wolfram/`. Preserve existing CAD-authoring and instrument-maker notebooks. Keep one analysis question per study and use separate case IDs for different sizes, configurations, meshes or measurements. Follow an explicit user preference for another format.

## Make the packet

From the skill folder use Python 3.11 or later. The only dependency is the standard library.

```sh
python scripts/notebook.py build assets/wolfram/example.json demo-only
python scripts/notebook.py check demo-only
```

The [example](../assets/wolfram/example.json) is synthetic. Start a new JSON document for the actual revision. Set title, revision, question, limits and a nonempty cases array. For each case give an ID starting with a letter, model, parameters, vary, low, high and basis. In basis identify each input's source and status, with a file and locator, measurement ID or explicit assumption. Vary one input. Require positive low < nominal < high in the same units. Choose the range from stock tolerances, measurements or documented sensitivity assumptions. It is not an operating range. Record target and acceptance criteria separately before examining results.

| Model | Required parameters | Quantity and limits |
|---|---|---|
| head01, head11 | diameter_mm, tension_N_m, density_kg_m2 | Ideal clamped head modes (0,1) and (1,1) in Hz. Use free vibrating diameter and surface mass. Excludes air, shell and bridge coupling. |
| ring_mass | mean_mm, rod_mm, density_kg_m3 | Mass in g of a round rod at its ring centerline diameter. Excludes joining and attachments. |
| rod_EI | rod_mm, modulus_GPa | Section bending stiffness in N m². Does not predict complete ring deflection or strength. |
| bar_EI | width_mm, depth_mm, modulus_GPa | Rectangular section EI in N m² about the width axis. Document grain direction. |
| string_tension | scale_mm, pitch_Hz, linear_g_m | Ideal speaking-length tension in N. Use actual linear mass for wound strings. |
| open_tube | effective_mm, sound_m_s | Half-wave frequency in Hz. Include end corrections in effective length. |

For head modes the Wolfram implementation uses the first positive zero of J0 or J1. Python uses the corresponding numerical constants. See the [Illinois circular membrane notes](https://courses.physics.illinois.edu/phys406/sp2017/Lecture_Notes/P406POM_Lecture_Notes/P406POM_Lect4_Part2.pdf#page=3). Use separate models or measured data when these idealizations cannot answer the question.

For an existing FEA, CFD or bench series use a case like this one. Supply two or more finite [x, y] pairs and axis names including units. Preserve sample order, sign and repeated observations. Keep different quantities separate. Cite the raw file, probe, frame, mesh or sampling conditions in basis.

```json
{"id":"probe_A","model":"series","input":"time_s","output":"pressure_Pa","points":[[0,0],[0.1,-2]],"basis":"Synthetic example only. Replace with the original data locator."}
```

For a new equation, adapt a project copy of both implementations and include a known-value regression before relying on it. Never relabel imported samples as an independent computation.

## Check and deliver

1. Run build with the real input path and a **new** destination, then check. This writes Study.nb, Study.wl, inputs.json, reference.csv, study-files.json and Git line-ending rules. Preserve the folder. Never replace missing project inputs with sample values.
2. Inspect source and notebook first. For trusted output, open Study.nb beside the other files and evaluate in order. The notebook has no initialization cells. The slider sweeps one input or selects a recorded point. The CSV gives the low, nominal and high rows in that order, or every supplied observation. Check units, limiting behavior and whether the recommendation changes. Avoid reporting machine precision as measurement accuracy.
3. For a kernel-only check, use a clean session, set dir to the verified local folder and evaluate each line in order.

```wl
Get[FileNameJoin[{dir, "Study.wl"}]]
data = Import[FileNameJoin[{dir, "inputs.json"}], "RawJSON"];
StudyCheck[data, Import[FileNameJoin[{dir, "reference.csv"}], "CSV"]]
```

4. Record the Python result, Wolfram version and agreement or discrepancies, and whether the interactive controls were visually tested. Mark unavailable checks explicitly. Without Wolfram, deliver the notebook plus Python table and a short plain-language interpretation. Include the inputs and results in the user's analysis handoff. Do not upload private inputs for remote evaluation without authorization.
5. In the [evidence packet](evidence.md), prefix the paths in study-files.json with the relative study directory when adding the four records to files. Include their revision and geometry hash in the corresponding analysis. Keep this inventory separate from the full manifest. Retain raw solver outputs and analysis scripts. The checker recomputes the Python table and detects file changes. It does not authenticate source data or run Wolfram. Agreement alone cannot confer an E grade, change prototype readiness or close a finding.
