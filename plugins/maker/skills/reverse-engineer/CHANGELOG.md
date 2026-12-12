# Changelog — reverse-engineer

## v1.8.0 — 2026-12-12

- Route live CAD requests through connector preflight or an explicit VBA fallback while preserving fabrication review.

## 1.7.0 — 2026-07-02 (parametric recreation branch)

Adds the Parametric Recreation Branch: the observation ledger can now end in
an executable parametric recreation (photo → image-conditioned code-CAD →
BOSL2/OpenSCAD, module per part, editable parameters), validated against an
objective mesh gate and labeled GENERATED with cost/provenance telemetry.

- `references/parametric-recreation.md` — CADAM+Fable prompt recipe built
  from the ledger, Supabase source extraction, min-wall display-geometry
  failure mode, sorted-extents envelope check, iteration-loop cost tracking.
- SKILL.md — new branch section, description + trigger phrases
  ("turn this photo into a 3D model", "recreate this as CAD").
- Proven on the 2026-07-02 four-instrument pilot series (fujara gate 1.000,
  sambuca/portative-organ 0.833, Tony-iterated lyre). Refs claude-skills #549,
  makerbench-hwe #609.

## v1.6.0 — 2026-06-20

- Wired the CADFit tools into SKILL.md as a dedicated mesh/scan branch that triggers only for real local mesh or point-cloud inputs.
- Documented the CADFit branch workflow: license gate, feature extraction, candidate scoring, correction/pruning, graceful fallback, and builder-handoff alignment.
- Added pytest drift coverage proving photo/sketch/description modes remain separate from the CADFit mesh branch and the fallback message stays present.
- Source: Epic #362 story #366.

## v1.5.0 — 2026-06-20

- Added `references/cadfit-correction-loop.md` documenting error-guided cut/union actions, termination criteria, backward pruning, and the IoU-is-not-correctness manufacturing guardrail.
- Added `scripts/cadfit_correction_loop.py` to map over/under-reconstruction residuals to correction actions, terminate on IoU/max-iteration/kernel/review gates, and prune redundant non-critical operations.
- Added pytest coverage for cut/union action mapping, kernel-failure simplification, pruning behavior, and manufacturing-review termination.
- Source: Epic #362 story #365.

## v1.4.0 — 2026-06-20

- Added `references/cadfit-test-cad-program.md` documenting the `test_cad_program()` scoring contract, runtime requirements, and safe public behavior.
- Added `scripts/cadfit_test_cad_program.py` to return CADFit-shaped Invalid-Ratio / Volumetric IoU feedback, catch syntax and kernel failure as normal score signals, and report unavailable CadQuery/OpenCascade environments gracefully.
- Added pytest coverage for deterministic mock IoU scoring, syntax failures, kernel-failure signals, and missing native kernel behavior.
- Source: Epic #362 story #364.

## v1.3.0 — 2026-06-20

- Added `references/cadfit-feature-extractor.md` defining the mesh-only Feature Extractor input/output contract and degraded behavior.
- Added `scripts/cadfit_feature_extractor.py` to return candidate sketch profiles, slicing planes, and revolution axes from local mesh metadata while gracefully degrading when no usable mesh is supplied.
- Added pytest coverage for structured candidate output, missing mesh degradation, non-watertight metadata, and unsupported extensions.
- Source: Epic #362 story #363.

## v1.2.0 — 2026-06-20

- Added `references/cadfit-setup-license.md` documenting CADFit setup, native dependencies, runtime availability, attribution, CC BY-NC 4.0 status, upstream patent notice, and the no-vendoring license gate.
- Added `scripts/check_cadfit_license_gate.py` plus pytest coverage so the CADFit license/runtime caveats stay explicit before tool wrapping proceeds.
- Source: Epic #362 story #367.

## v1.1.0 — 2026-05-10

- Add mandatory image-access preflight (workflow step 0) with five `image_access_mode` values: `direct`, `file-path`, `description-only`, `missing`, `partial` (plus `named-object` for prose-only object identification).
- Add standardized **degraded-mode banner** required at the top of every artifact when image access is not `direct`; banner pattern is parseable by tooling.
- Add required `intake:` YAML block to `references/observation-template.md` and `references/builder-handoff-template.md` carrying `image_access_mode`, source qualifiers, recovery path, and confidence ceiling.
- Add **provisional-by-default** rule for builder handoffs derived from degraded intake.
- Add dimensional-confidence cap to `references/confidence-language.md`: absolute dimensions and specific materials are capped at `low` confidence under degraded intake.
- New `references/image-access-recovery.md` with per-runtime recovery prompts (Claude Code, Codex CLI, web vision, Gemini CLI text mode, mobile zip-upload).
- New `scripts/check-reverse-engineer-banner.sh` validator (shellcheck-clean) and pass/fail fixtures under `tests/fixtures/reverse-engineer-banner/`.
- New `tests/test-reverse-engineer-banner.sh` smoke test driver.
- Closes acceptance criteria from issue #70.

## v1.0.0 — 2026-05-09

- Initial skill: structured reverse-engineering analysis for unknown artifacts.
- Cross-platform intake fallback and sync doc added.
- Public-scrub pass: private names and paths removed.
