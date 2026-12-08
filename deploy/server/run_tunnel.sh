#!/bin/bash
# Publish the backend on the Internet with a Cloudflare quick tunnel (no account needed).
# Prints a https://<random>.trycloudflare.com link; the link changes on every start.
# Run in the same place as the backend (it connects to 127.0.0.1:9090). Ctrl+C to stop.
#
#   bash deploy/server/run_tunnel.sh
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
exec cloudflared tunnel --no-autoupdate --url http://127.0.0.1:9090
