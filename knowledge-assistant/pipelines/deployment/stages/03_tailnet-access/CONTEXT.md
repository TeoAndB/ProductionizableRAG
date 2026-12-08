# 03_tailnet-access - the private link

One job: the tech lead opens the assistant from the phone over HTTPS inside their tailnet, and nothing else on the
laptop is reachable from any network.

## Inputs
- Working (this run): `pipelines/deployment/stages/02_hardening/output/report.md`
- Reference (every run): `../plans/secure_hosting_icm_plan.md` (stage 03), `../project_governance.md` (D22, D29)
- Reference (every run): `_shared/access-model.md`, `_shared/stack.md`

Do NOT load: the graph, the eval sets.

## Process
1. If an input is missing or empty, stop and say which.
2. `host.sh` (`up`, `down`, `status`, `users [--reset NAME]`, `policy`): `ufw` deny incoming, allow 443/tcp on
   `tailscale0` only; Tailscale from its official apt repository; `tailscale serve --https=443` (never Funnel);
   logins written once to a mode-600 file, never shown in a transcript. Never `docker compose down -v`.
3. `_tools/hosting.py policy`: the access rule (tailnet members may reach the laptop on 443 only).
4. `HOSTING.md` for people; `_shared/` updates (access model, roles, stack).

## Outputs
- `report.md` -> `output/`
- `check.md` -> `output/`

## Check
`.venv/bin/python _tools/check_hosting.py` (all stages): shellcheck; the firewall rules; Tailscale signed in;
`serve` sends 443 to the api only and Funnel is off. **Person:** the phone login (`employee` gets the labelled
general answer to the VaR question, `trading` the document answer), the access rule pasted, two-factor sign-in on,
passwords moved to a password manager.
