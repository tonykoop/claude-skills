# Grade the evidence for one quantity

Write one row per claim. Include design revision, case, quantity and location, evidence paths, decision threshold and timing, outcome, grade, limiting assumption and cheapest next test. Keep measured values separate from model predictions. A well-supported failure can be more useful than an uncertain pass.

| Level | Minimum review evidence |
|---|---|
| E0 | Unsupported assertion, unavailable evidence or unidentified revision. |
| E1 | Qualitative observation with traceable context. A screenshot alone stops here. |
| E2 | Documented numerical estimate or reported result with identifiable inputs, units and assumptions. |
| E3 | Replayable calculation or case with matching inputs, settings, method and output for this quantity. State whether independently rerun and the observed differences. |
| E4 | E3 plus verification of the deciding quantity against an independent benchmark or calculation and numerical sensitivity within a justified tolerance. For discretized models show relevant convergence and balance checks. |
| E5 | E4 plus independent physical measurements on matching hardware within a declared range, uncertainty and acceptance tolerance. Separate calibration data from held-out tests. |

Record seven integer scores from 0 (absent), 1 (assumed or weak), 2 (documented but limited), 3 (checked for this case) to 4 (independently corroborated over the stated range). Explain bottlenecks with locators. Never sum or average these scores.

| Axis | Ask |
|---|---|
| model_fit | Are relevant physics, supports and failure modes represented? |
| input_quality | Are loads and properties measured or only plausible? |
| verification | Do units, balances, references and refinements support this quantity? |
| reproducibility | Could another person recreate this exact run? |
| validation | What independent physical observations match, with what error? |
| uncertainty | Could plausible variation change the decision? |
| applicability | Does the case cover this configuration and operating range? |

Use the highest level whose prerequisites actually hold. Missing provenance or mismatched load directions can leave a replayable displacement at E3 for the deck but only E1 or E2 for the proposed instrument. Cap singular peak interpretations at E2 and mark acceptance undetermined. A repeated solve of one mesh alone cannot earn E4. Do not promote a threshold or sampling distance selected after seeing results to a confirmatory test.

Keep three fields separate. Evidence measures support, acceptance records met, not met, exploratory or undetermined, and L0–L4 comes from independent build history. Never put a single E badge on an entire instrument. Link public rows to their exact revision and evidence. Expire applicability after a relevant change.
