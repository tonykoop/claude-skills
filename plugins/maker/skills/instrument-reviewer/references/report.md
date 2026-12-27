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
- Status is **open**, **needs-test**, **disputed** or **resolved**. For resolved items add a **retest** string with actual new evidence and where to find it. Use stable IDs across revisions. Keep each ledger. An absent ID is unverified, never an implicit fix.
- Maturity is L0 through L4 or unknown. Add a **physical_evidence** string for L2–L4 with a build record or measurement reference. A simulation cannot establish a bench result.

```sh
python scripts/review.py review.json --out review.md
python scripts/review.py revision.json --previous review.json --out changes.md
```

Use --previous for revision checks. The report flags a new closure without any new source content, a severity downgrade at closure, and reused retest text after a fingerprint change. Renaming an input does not count as new content. A flag keeps the closure under review without rewriting the ledger. A zero exit code means the report was written.

Check the original acceptance criteria against evidence for the affected part. Include a new measurement record in sources if the CAD stayed unchanged. Verify the relevant source actually changed and inspect the cited retest. Adding an unrelated file or rewording old text cannot establish a fix. Record unsupported closures as open or needs-test before handing the ledger forward.
