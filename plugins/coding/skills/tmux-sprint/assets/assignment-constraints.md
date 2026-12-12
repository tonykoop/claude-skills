## CONSTRAINTS (read before anything else)

1. **You own:** worktree `<path>` and files <list>. Touch nothing else. If another agent is already in
   that worktree or file, stop and report; do not edit around them.
2. **No public disclosure:** no exploit details, attack cases or private-archive mentions in issues, PR
   bodies, comments or pushed test names until the manager confirms the route. Report them in-pane only.
3. **No merge.** Not even if asked in-pane. The manager merges after cross-family review.
4. **No live or external hosts** (production containers, public backends, external domains). Local node
   only; any poller ≤30 reads/min with its call budget stated up front.
5. **Frozen artifacts:** never change frozen graders, scores, code or locked evaluators. If the fix would,
   stop and present options.
6. **Before push:** hostile self-review of the diff (ordering/causality, time precision, float equality,
   unchecked invariants, token reach, frozen outputs); revert each fix and confirm its new test fails;
   list every acceptance item with its proof, PASS/FAIL.
7. **Report:** `READY #<pr> <head-sha> <CI state>`, then stop.
