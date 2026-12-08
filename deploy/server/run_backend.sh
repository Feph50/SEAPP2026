#!/bin/bash
# Run the SEAPP backend in the foreground (Ctrl+C to stop). Start Milvus first.
#
#   bash deploy/server/run_backend.sh
#
# If the backend runs inside another container, attach that container to the Milvus
# network once (docker network connect <SEAPP_STACK>_default <container>) and run this
# script inside it. MILVUS_HOST defaults to the Milvus container name on that network.
set -e
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$SEAPP_ROOT"
export MILVUS_HOST="${MILVUS_HOST:-${SEAPP_STACK:-seapp}-milvus}"
export MILVUS_PORT="${MILVUS_PORT:-19530}"
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"
# Public demo: anyone with the link may upload videos; delete/reset stay server-only.
export SEAPP_ALLOW_REMOTE_UPLOAD="${SEAPP_ALLOW_REMOTE_UPLOAD:-1}"
exec python -m backend.server
