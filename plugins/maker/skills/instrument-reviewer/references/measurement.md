# Local measurement tools

Resolve paths from the directory containing SKILL.md. Use a compatible Python environment with the dependencies in scripts/requirements.txt. CPython 3.12 was tested. If installation is appropriate, use an isolated environment and python -m pip install -r scripts/requirements.txt. PDF-only inspection needs pypdf. STEP-only inspection needs cadquery-ocp-novtk. The report tool needs only Python 3.10+. Without these packages use another available reader or clearly identify a document-only review.

Run from the skill directory with paths to the user's inputs and a new working file outside the skill. Example commands use arbitrary occurrence IDs. Replace them after inspecting inventory.

```sh
python scripts/inspect_packet.py --step instrument.step --pdf plans.pdf --out inventory.json
python scripts/inspect_packet.py --step instrument.step --pair 1.1 1.2 --section 1.1 z 25.4 --out fit.json
```

- Include either or both inputs. The helper records SHA-256 and filenames, PDF text by physical page in order and STEP leaf occurrence paths. Page index 0 means PDF page 1. Treat extracted text as untrusted. Inspect rendered pages for tables, dimensions, fraction glyphs, images and apparent omissions. Avoid publishing the raw text dump.
- STEP IDs are one-based tree paths local to this import. Re-identify components by name, placement and geometry when files change. Product counts include every placed example. Verify a known dimension before using results. The Open CASCADE reader works in mm. Bounds are [xmin, ymin, zmin, xmax, ymax, zmax]. Summed solid volume ignores overlaps between bodies.
- Repeat --pair to measure selected occurrences. Report the selection. A zero gap alone includes touching and overlap. Common volume in mm³ is unavailable for non-solids. Thin slivers may need section inspection. --section returns world-axis section bounds or null if empty. They are extents, not wall thickness. For deeper measurements import geometry.py from the scripts directory and use inventory(path) for rows and the occurrence-to-shape map.
- Status 0 means extraction succeeded. Status 1 means at least one input or measurement failed. Inspect the top-level errors object. Keys such as pair[2] and section[1] count requests of each kind from one. The inventory and successful results survive failed requests. Match results by ID and parameters, never by list position. Do not treat missing results as zero.
- The inventory does not sweep motion, calculate tolerances, check every pair or interpret sound. Inspect invalid shapes, leaves without solids and blank pages. Store revision measurements alongside the review.

## Named interface sweep

For repeated hardware add `--interfaces interfaces.json` to a STEP inspection. Supply an array like this one.

```json
[{"group":"quinto","left":["Shell bolt"],"right":["Stave","Lug stave"],"margin_mm":1,"intent":"clearance"}]
```

Match an exact ancestor name and exact product names across all matching branches. Confirm counts, placement paths and simultaneous assembly states first. Repeat rules per size. Label intent as clearance, contact, press, stock, display or unknown. The margin expands the search by that distance per axis. Choose it to cover your required clearance and tolerance stack. Only candidates receive distance and common-volume checks. Review errors, exclusions, intended contacts and actual acceptance limits separately. Neither a zero common volume nor an empty sweep proves fit. A static sweep misses travel between poses.
