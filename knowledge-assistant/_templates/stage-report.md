---
stage: {pipeline}/{NN_name}
status: {planned | built | checked}
check: {pass | fail: why | provisional: awaiting human review}
date: {YYYY-MM-DD}
---
# {NN_name} - report

## Plan
{Written before implementing: 3-8 bullets, what will be built and how it will be checked.}

## What was built
| File | Purpose |
|---|---|
| `{path}` | {one line} |

## Results
{The numbers: counts, durations, sizes, memory. Commands that produced them.}

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| {what} | {why} | {D-number or "none"} |

## Check
Command: `{command}` -> `check.md` first line: `{verdict}`.
{Attempts, failures and fixes, if any.}

## For the next stage
{What the next stage can rely on; anything it must watch out for.}
