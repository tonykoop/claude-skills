# Review and revision handoff

Lead with what can proceed and what needs correction. Give one or two things worth preserving. Keep the shop decision separate from the library evidence level. For full reviews save a UTF-8 JSON ledger with the following fields. Each string should be a concise statement a builder can check. Use the exact sources object from inspect_packet.py or compute file hashes independently. Keep local paths out of shared reports.

```json
{
  "instrument": "Stable design name",
  "revision": "Drawing revision or commit",
  "sources": {"step": {"file": "body.step", "sha256": "<64 hex characters>"}},
  "maturity": "L1",
  "scope": "Indicate configurations, parts, steps and methods sampled.",
  "limitations": "Name unverified claims and unavailable evidence.",
  "next_test": "Describe the smallest useful trial and when to stop.",
  "findings": [{
    "id": "F01",
    "title": "Short, specific issue",
    "severity": "major",
    "status": "open",
    "location": "Assembly path or part, PDF page and operation",
    "evidence": "Label observations and assumptions. Give the calculation with units.",
    "impact": "What could happen at the bench?",
    "action": "What should the next revision change?",
    "test": "How will another reviewer decide whether the issue is closed?"
  }]
}
```

- Use **blocker** to hold the affected operation, **major** for likely rework, fit or performance concerns, **minor** for smaller corrections. Record uncertainty in evidence. Do not turn unknowns into confirmed failures.
- Status is **open**, **needs-test**, **disputed** or **resolved**. For resolved items add a **retest** string with the method, actual result, revision and location, plus **retest_source** containing one exact key in sources, e.g. "bench". Keep all ledgers with stable IDs and the original acceptance test.
- Maturity is L0 through L4 or unknown. Add a **physical_evidence** string for L2–L4 with a build record or measurement reference. A simulation cannot establish a bench result.

```sh
python scripts/review.py review.json --out review.md
python scripts/review.py C.json --previous A.json --previous B.json --strict --out changes.md
```

Supply the full history oldest first. Strict mode writes the report and exits 3 for omitted IDs or questionable closures, including unverified resolutions at the start of history. A missing or unknown current citation is an input error (2). A legacy ledger without citations can serve as history, with its closures pending. Exit 0 never implies a safe build or zero open findings.

The cited file must have new content at closure, even if another file changed. Return to the original test and severity. Repeat retests when inputs change. A pending item needs fresh evidence and a new retest or explicit reopening. Renaming a source cannot establish new content. The script compares declared hashes. Independently verify the files, chronology and relevance.

Check the original acceptance criteria against evidence for the affected part. Include a new measurement record in sources if the CAD stayed unchanged. Verify the relevant source actually changed and inspect the cited retest. Adding an unrelated file or rewording old text cannot establish a fix. Record unsupported closures as open or needs-test before handing the ledger forward.

## Verified review and author handoff (1.1)

Existing ledgers still render. For new full reviews add a finding-level `basis` of `measured` (identify CAD or bench), `calculated`, `conflict`, `unverified` or `owner`, plus `source_ids` listing ledger source keys. Severity describes the consequence. An unknown load limit can block operation without demonstrating failure. An owner preference alone need not block unrelated work.

Use paths relative to the evidence root. Include measurement artifacts as sources when relied upon. For family work add a top-level object like this, with a separate row per size and jig application. Freeze expected items against the handoff first.

```json
{"coverage":{"expected":["alto","cradle / alto"],"rows":[
 {"item":"alto","depth":"full","detail":"Traced stock through tuning. See F01."},
 {"item":"cradle / alto","depth":"not checked","detail":"No matching fixture supplied."}
]}}
```

Use `sampled` for partial checks and identify stations, omissions and exclusions. Full means the workflow was traced, never continuous motion or physical certification.

```sh
python scripts/evidence.py packet packet/files.sha256
python scripts/review.py review.json --root packet --verified --out review.md --coverage-out coverage.md --author-out author.md
```

Use fresh output paths for each run. The verified mode requires a root, basis and source IDs for every finding, including the retest source for closed findings. It includes strict history checks. For legacy reviews use `--strict` with optional `--root`. Omit the coverage switch for a single item without coverage. Add previous ledgers oldest first for a retest. Check each historical packet against its own root separately. These checks verify listed files and declared coverage, not whether the inventory is complete or a citation supports a claim. Compare the manifest hash with an independent expected digest where supplied. Never run packet code. Share author requests only when authorized.
