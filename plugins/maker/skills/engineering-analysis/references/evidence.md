# Portable evidence packet, version 0.1

Prefer a small downloadable directory alongside a share link. Preserve the original archive and record its digest outside the packet. Check archive paths, sizes, links and file types before extracting to an isolated directory. Review any executable content, includes, dynamic libraries, macros and solver hooks before deciding whether a local replay is appropriate. Scrub credentials and private paths before sharing. Never assume a hosted session will remain accessible.

From the skill directory run Python 3.11 or later, standard library only.

```sh
python scripts/evidence.py assets/example
python scripts/evidence.py /path/to/unpacked-case > screening.json
```

The [minimal manifest](../assets/example/manifest.json) is a synthetic calculation. Start with a copy outside the skill. Use UTF-8 JSON and forward-slash relative paths. Hash the exact distributed bytes with SHA-256, including compression. Keep the manifest outside its own files list. Version 0.1 uses the following contract.

- **design** identifies name, revision, units, configuration, readiness and geometry_sha256, a list of digests of files with role geometry. Use a dimension table when no CAD exists. Preserve the geometry-to-analysis transformation and source revision.
- **files** lists path, role, origin and lowercase sha256 for each payload. Include native case, input deck, mesh, settings, raw results, processing script, logs and a compact CSV when available. Identify original exports, reconstructions and hand calculations separately. List missing data under unavailable.
- **materials** records id, name, symmetry, axes for orthotropic data and properties keyed by parameter, each with value, unit, basis and source. **assumptions** lists id, statement, effect and status. Link both by ID in each analysis.
- **analyses** gives each case a unique id, question, method, model, geometry_sha256, solver name/version/access, provenance origin and optional listed script, boundary_conditions, mesh (null or object with input_file when supplied), convergence, results, acceptance and credibility. Preserve actual commands as data. Record result name, value, unit, optional file, uncertainty, singular flag and exact locator. A range has null value and numeric low/high.
- Each criterion has quantity, sense (at_least or at_most), limit, matching unit, set_before_solving boolean and outcome (met, not_met or undetermined). Use separate names for different endpoints. Add reasons for unknowns. Record seven [scores](grades.md), overall author grade and reasons. Link measurements to specimen IDs, raw data, equipment, conditions and error bounds.

Exit 2 means an input or consistency error. Exit 0 means the structural screen completed. The per-result packet_ceiling is a conservative triage hint capped at E3 and at the declared case grade. A result without its own file can be under-credited. A listed file can be unrelated. Check contents and applicability by hand. A digest detects changed bytes relative to the manifest, never authorship. Keep screening output outside the source directory.

For a potential E3 replay use file roles "solver input" and "result". Include a nonempty mesh.id and the identical mesh_id on each matching result. A fine-mesh result paired with only a medium-mesh deck cannot qualify. Older packets without these fields screen conservatively. Check that identifiers match actual node counts and files.

## Mechanical replay

For a fixed-load audit, include the results table and interpretation. Attach a [study notebook](notebooks.md) when requested or when interaction helps answer the question. Record model outputs, imported observations and actual solver results separately. A matching notebook table only checks the data or equations represented in that notebook.

Recover the actual load vector from distributed loads and verify sign, frame, reaction balance, moments, units, symmetry fraction, restraints and preload. Check material direction, contact opening, friction and joint stiffness. Compare at least three mesh levels where possible, including quality, element order and a fixed physical probe. Compare the same stress convention and averaging. Report reaction, displacement, stress and failure mechanism separately. A rising peak at a sharp corner stays unresolved even when remote motion settles. Request physical radius, weld details, an applicable evaluation method or appropriate tests.

## Flow and acoustics

For OpenFOAM request initial fields, constant and system dictionaries, mesh or generator with boundary patches, solver version, time controls, turbulence and wall assumptions, fluid state, run logs and time series. For other solvers request equivalents. Check mass balance including storage, residuals and stability of the actual observable. Compare mesh, time step, domain extent, sampling rate and window. Separate transient startup and repeatable behavior. Record reference pressure, sign, probe coordinates and uncertainty. A steady pressure drop cannot establish radiated sound. For brass, compare bore impedance peaks and losses with a measured sweep under the same termination before inferring playable notes.

When only a hosted artifact exists, request a static export of setup and tables. A later reconstruction is a separate case. Never describe a reconstruction as a rerun of inaccessible original solver internals.
