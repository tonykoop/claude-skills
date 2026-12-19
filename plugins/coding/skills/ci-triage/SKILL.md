---
name: ci-triage
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Read-only CI and Dependabot health triage across scoped WRFCoin repositories. Verify workflow events, exact commits, pending evidence, permissions and current runner policy. Never make changes during triage.
---

# WRFCoin CI triage

Start with the named repository or list active public projects if the owner requests an organization-wide pass. Preserve the requested visibility. Keep private repos, credentials and internal evidence out of public reports.

## Check the revision and workflow

```bash
gh api "repos/$REPO/pulls/$PR" --jq '[.head.sha,.base.sha,.draft,.state]'
gh pr view "$PR" -R "$REPO" --json statusCheckRollup,headRefOid
gh run list -R "$REPO" --commit "$SHA" --limit 100 --json databaseId,name,event,headSha,status,conclusion
gh api --paginate "repos/$REPO/actions/runs/$RUN/jobs?per_page=100" --jq '.jobs[] | [.name,.status,.conclusion,.run_attempt]'
```

Compare the PR rollup with runs for the exact commit. Separate branch push, PR merge-tree, pull_request_target, schedule and post-merge results. Check attempts and timestamps. A workflow may fail at startup with zero jobs. Verify that required checks actually executed. A pending integration ratchet can require its configured follow-up run. Do not retry while that dependency runs.

For a failure inspect the step, annotations and narrowly redacted log evidence. Distinguish assertion failures, missing dependencies, policy and billing, runner or queue delays, stale evidence, baseline lint and a flake confirmed by a repeat on identical input. Compare the workflow at the base before assigning a regression. Never dump logs or credentials.

## Runner policy

Read the named kit and current workflow labels. CT102 archive runners were retired in December 2026. Zero registered runners there is expected under that policy. Verify a later change before interpreting a count. An active runner on a private build host can itself be a release blocker. Do not enable, disable or cancel anything. A denied API request or hidden repository is unknown, never zero. A job title is insufficient evidence of where it ran.

## Dependencies and delivery

For Dependabot use the paginated alerts API and the open PR list only when authorized for that repository. Separate advisories from failing checks, identify direct consumers, active versions and patches, and flag duplicates. A 403 or 404 does not establish disabled alerts. Report uncertainty without exposing private detail.

Report the UTC cutoff, repo, revision, workflow name, event, attempt, link, evidence, risk, owner and next narrow check. Keep the report in chat or the authorized private output. Preserve read-only scope. A fix, rerun, label, comment or merge requires authority covering that action.
