provisional: awaiting human review

# 05_cd - check (2026-12-07 16:48 UTC)

Command: `.venv/bin/python _tools/check_cd.py`
(a drill: a local bare `origin`, a fake CI status, the real containers).

| Check | Result | Detail |
|---|---|---|
| drill set up: bare origin, deploy clone, .env and .venv linked | ok | 31ffa58 |
| A: CI passed -> deployed, live reports it, smoke ok | ok | 21 s; live 31ffa58; 2026-12-07T16:47:07Z 31ffa58: deployed and healthy in 21 s |
| B: CI failed -> skipped, A keeps running | ok | live 31ffa58; 2026-12-07T16:47:07Z 3f04d41: skipped, CI failure |
| C: broken release -> rolled back to A within 3 minutes | ok | 70 s; failed at health; live 31ffa58 |
| C: not retried on the next pass | ok | aa1137d failed before; waiting for a new commit on main |
| D: paused -> nothing deployed | ok | paused (./host.sh deploy --resume) |
| D: resumed -> deployed after the failed one | ok | 19 s; live 88da8a9 |
| E: nothing new -> nothing done | ok | 0.1 s; up to date: 88da8a9 |
| deploy.log records every step | ok | 8 lines |
| api restored from the working copy (hosted mode) | ok | live 3ca231d-dirty |

Still for a person (the tech lead):
- after `secure-hosting` is merged to `main` on GitHub (stage 04's PR):
  `./host.sh deploy --install`, then
  `loginctl enable-linger "$USER"` so the timer also runs while you are logged out
- merge a small PR (for example a wording change on the login page); within 10 minutes
  `./host.sh deploy --status` shows it deployed and the phone shows the change

When these are done and the tech lead signs off, the first line becomes `pass`.
