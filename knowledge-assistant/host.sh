#!/usr/bin/env bash
# host.sh - run the Knowledge Assistant on this laptop and open it from your phone (deployment stages 01-05).
#
#   ./host.sh up                     start everything and open the private link (first run: installs Tailscale,
#                                    creates the five logins, turns on the firewall)
#   ./host.sh down                   close the link and stop the containers (data is kept)
#   ./host.sh status                 what is running, the link, the firewall
#   ./host.sh users                  new passwords for all five logins (written to ~/knowledge-assistant-logins.txt)
#   ./host.sh users --reset NAME     a new password for one login (employee, trading, investment, compliance, admin)
#   ./host.sh policy                 print the Tailscale access rule to paste in the admin console
#   ./host.sh deploy                 one deploy pass: deploy main if it moved and its CI passed (stage 05, D30)
#   ./host.sh deploy --install       the deploy clone + a systemd user timer: a pass every 5 minutes
#   ./host.sh deploy --pause         passes do nothing (dev work on the same containers); --resume to undo
#   ./host.sh deploy --status        what is deployed; --uninstall removes the timer
#
# Safety (D29): the link works only on devices signed in to your Tailscale account (never public); the firewall
# lets those devices reach only HTTPS; every page needs a login; the app runs in a locked-down container with a
# read-only database account. Never runs `docker compose down -v` (that would delete the knowledge base).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

PY=.venv/bin/python
API=http://127.0.0.1:8000
LOGINS="$HOME/knowledge-assistant-logins.txt"   # mode 600; plain passwords never go to the terminal

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\033[31mError: %s\033[0m\n' "$*" >&2; exit 1; }

compose() {
  local files=(-f infra/compose.yml)
  if docker info --format '{{json .Runtimes}}' 2>/dev/null | grep -q nvidia; then files+=(-f infra/compose.gpu.yml); fi
  files+=(-f infra/compose.hosted.yml)
  docker compose "${files[@]}" --env-file .env "$@"
}

preflight() {
  command -v docker >/dev/null || die "Docker is not installed."
  docker info >/dev/null 2>&1 || die "Docker is not running (or you are not in the docker group)."
  [[ -x $PY ]] || die "No .venv: run 'poetry install' in $(pwd) first."
  [[ -f .env ]] || die "No .env: copy .env.example to .env and fill it in."
}

wait_for() {  # wait_for URL SECONDS
  local end=$((SECONDS + $2))
  until curl -fsS -o /dev/null "$1" 2>/dev/null; do
    ((SECONDS < end)) || return 1
    sleep 2
  done
}

ensure_reader_role() {
  say "Read-only database account for the API"
  $PY _tools/hosting.py apply-reader >/dev/null   # the password goes in on stdin, never on a command line
}

ensure_firewall() {
  if sudo ufw status | grep -q "Status: active" && sudo ufw status | grep -q "tailscale0"; then return; fi
  say "Firewall: block all incoming connections, except HTTPS from your Tailscale devices"
  sudo ufw default deny incoming >/dev/null
  sudo ufw default allow outgoing >/dev/null
  sudo ufw allow in on tailscale0 to any port 443 proto tcp comment 'knowledge-assistant: tailscale serve' >/dev/null
  sudo ufw --force enable >/dev/null
}

ensure_tailscale() {
  if ! command -v tailscale >/dev/null; then
    say "Installing Tailscale from its official package repository"
    local codename
    # shellcheck disable=SC1091
    codename=$(. /etc/os-release && echo "$VERSION_CODENAME")
    curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/${codename}.noarmor.gpg" |
      sudo tee /usr/share/keyrings/tailscale-archive-keyring.gpg >/dev/null
    curl -fsSL "https://pkgs.tailscale.com/stable/ubuntu/${codename}.tailscale-keyring.list" |
      sudo tee /etc/apt/sources.list.d/tailscale.list >/dev/null
    sudo apt-get update -qq && sudo apt-get install -y -qq tailscale
  fi
  sudo systemctl enable --now tailscaled >/dev/null 2>&1
  if ! tailscale status >/dev/null 2>&1; then
    say "Sign this laptop in to Tailscale (a browser link follows; use the same account as on your phone)"
    sudo tailscale up --operator="$USER" --ssh=false
  fi
  sudo tailscale set --operator="$USER" >/dev/null 2>&1 || true
}

git_sha() {  # the commit the image is built from: /api/v1/health/live reports it as "release"
  local sha
  sha=$(git rev-parse --short HEAD 2>/dev/null) || { echo unknown; return; }
  git diff --quiet HEAD -- . 2>/dev/null || sha="$sha-dirty"
  echo "$sha"
}

link_url() {
  tailscale status --json 2>/dev/null | $PY -c 'import json,sys; print("https://" + json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'
}

cmd_up() {
  preflight
  $PY _tools/hosting.py ensure-secrets
  if ! $PY _tools/hosting.py has-users; then
    say "Creating the five logins"
    $PY _tools/hosting.py users --to-file "$LOGINS"
    echo "    Save them in a password manager, then delete $LOGINS"
  fi
  say "Starting the database"
  compose up -d postgres >/dev/null
  compose up -d --wait postgres >/dev/null
  ensure_reader_role
  say "Building the assistant image (quick when nothing changed)"
  GIT_SHA=$(git_sha) compose build -q api
  say "Starting the models and the assistant (first start can take a few minutes)"
  compose up -d >/dev/null
  wait_for "$API/api/v1/health/live" 300 || die "The assistant did not start: run ./host.sh status, then 'docker logs knowledge-assistant-api-1'."
  ensure_firewall
  ensure_tailscale
  say "Opening the private link (HTTPS inside your tailnet only, never public)"
  echo "    If a link to turn on HTTPS for your tailnet appears below, open it; this step then continues by itself."
  if ! tailscale serve --bg --https=443 "$API"; then
    die "tailscale serve failed. In the Tailscale admin console, turn on MagicDNS and HTTPS certificates, then run ./host.sh up again."
  fi
  local url; url=$(link_url)
  echo
  say "Ready: $url"
  echo "    Open it on your phone (Tailscale app on and signed in to the same account), then sign in."
  if command -v qrencode >/dev/null; then qrencode -t ANSIUTF8 "$url"; fi
  echo "    Recommended once: ./host.sh policy, and paste the rule in https://login.tailscale.com/admin/acls"
}

cmd_down() {
  preflight
  if command -v tailscale >/dev/null; then
    say "Closing the link"
    tailscale serve reset >/dev/null 2>&1 || sudo tailscale serve reset >/dev/null 2>&1 || true
  fi
  say "Stopping the containers (data is kept)"
  compose stop >/dev/null
}

cmd_status() {
  preflight
  say "Containers"; compose ps --format 'table {{.Service}}\t{{.Status}}'
  say "Assistant"; curl -fsS "$API/api/v1/health/live" 2>/dev/null && echo || echo "not answering"
  if command -v tailscale >/dev/null && tailscale status >/dev/null 2>&1; then
    say "Link"; tailscale serve status 2>/dev/null || echo "closed"; link_url
  else
    say "Link"; echo "Tailscale not installed or not signed in"
  fi
  say "Firewall"; sudo ufw status | head -n 12
  say "Deployer"; $PY _tools/deploy.py status
}

cmd_deploy() {
  case "${1:---run}" in
    --run) preflight; $PY _tools/deploy.py run ;;
    --install | --uninstall | --pause | --resume | --status) $PY _tools/deploy.py "${1#--}" ;;
    *) die "usage: ./host.sh deploy [--install|--uninstall|--pause|--resume|--status]" ;;
  esac
}

cmd_users() {
  preflight
  $PY _tools/hosting.py users "$@" --to-file "$LOGINS"
  if compose ps --status running --services 2>/dev/null | grep -qx api; then
    say "Restarting the assistant so the new passwords apply"
    compose up -d api >/dev/null
  fi
}

cmd_policy() {
  command -v tailscale >/dev/null || die "Tailscale is not installed yet: run ./host.sh up first."
  echo "Paste this in https://login.tailscale.com/admin/acls (it replaces the default 'everything may reach"
  echo "everything'): your devices may reach this laptop only on HTTPS, and nothing else."
  $PY _tools/hosting.py policy "$(tailscale ip -4 | head -n 1)"
}

case "${1:-}" in
  up) cmd_up ;;
  down) cmd_down ;;
  status) cmd_status ;;
  users) shift; cmd_users "$@" ;;
  policy) cmd_policy ;;
  deploy) shift; cmd_deploy "$@" ;;
  *) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
