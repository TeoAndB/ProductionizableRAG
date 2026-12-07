---
stage: deployment/03_tailnet-access
status: checked
check: "provisional: awaiting human review"
date: 2026-12-07
---
# 03_tailnet-access - report

## Plan
- Bring `host.sh` and `HOSTING.md` over from the draft; review; update for the stage split.
- Logins go to a mode-600 file, never to a terminal or a transcript (the plan's rule).
- `hosting.py policy` prints the Tailscale access rule; offline tests for the account tool.
- Check with `_tools/check_hosting.py` (all stages): every stage-01 and stage-02 check again, plus shellcheck, the
  firewall and Tailscale.

## What was built
| File | Purpose |
|---|---|
| `host.sh` | `up`, `down`, `status`, `users [--reset NAME]`, `policy`; firewall, Tailscale install and sign-in, `tailscale serve --bg --https=443` (never Funnel) |
| `_tools/hosting.py` | `policy IP` (tailnet members -> laptop:443 only; `ssh: []`); `users --to-file` appends on `--reset` |
| `tests/unit/test_hosting_tool.py` | 7 offline tests on a temporary `.env`: secrets once and mode 600, hashes only in `.env`, passwords only in the file, `--reset` changes one account and keeps the file, refusals, the rule, CLI errors |
| `_tools/check_hosting.py` | `--stage access`; no `--stage` runs all three and writes this stage's `check.md` |
| `HOSTING.md` | for people: dev vs hosted, first run, the logins, the six security layers, checks, troubleshooting |
| `_shared/access-model.md` | the hosted row: groups from the account, the cookie, the lockout |

## Review fixes (against the draft)
| Finding | Fix |
|---|---|
| `host.sh up` printed the five passwords to the terminal and waited for Enter | written to `~/knowledge-assistant-logins.txt` (mode 600); `up` no longer waits |
| `host.sh users --reset NAME` printed the password too | appended to the same file (the other passwords stay in it) |
| The reader account was built in bash with `printf` + psql | `hosting.py apply-reader` (stage 02), shared with the deployer |
| The account tool had no tests | 7 offline tests |

## Results
`.venv/bin/python _tools/check_hosting.py` (all stages): **33/33 script checks ok, 1 pending**.
- Stages 01 and 02 again: all ok (login, groups 2/4/3/6/6, `/ask` per account, lockout, container, reader).
- `shellcheck host.sh` clean; `./host.sh` prints its usage; 7 hosting tool tests pass.
- Firewall: active, deny incoming, only `443/tcp on tailscale0` (IPv4 and IPv6), set up on 2026-12-06 by the draft
  run and unchanged.
- Tailscale 1.106.4 installed; **`NeedsLogin`**: the laptop is not signed in, so `serve` and Funnel cannot be
  checked yet. That row stays `pending` until the tech lead runs `./host.sh up`.
- `links.py`: 0 broken.

## Decisions made in this stage
| Decision | Why | Governance ref |
|---|---|---|
| The agent did not run `./host.sh up` | it needs the tech lead's Tailscale sign-in (a browser link), and it opens the link to the phone | D13, D29 |
| Passwords never printed, only written to a mode-600 file | the plan's rule; a terminal or agent transcript is not a safe place | D29 |
| The access rule uses the laptop's Tailscale IP and `autogroup:member` | narrowest rule that still lets the tech lead's devices in; `ssh: []` closes Tailscale SSH | D29 |

## Check
Command: `.venv/bin/python _tools/check_hosting.py` -> `check.md` first line: `provisional: awaiting human review`
(attempt 1). **Person:** `./host.sh up` and sign the laptop in; the phone login (`employee` gets the labelled
general answer to the VaR question, `trading` the document answer); paste the rule from `./host.sh policy`;
two-factor sign-in on; passwords into a password manager. Then re-run the check: the Tailscale row must be ok.

## For the next stage
- CI (stage 04) runs the same offline tests on GitHub, so `tests/unit/test_hosting_tool.py` must stay offline.
- `host.sh` is the place for `deploy` (stage 05); it must stay shellcheck-clean.
