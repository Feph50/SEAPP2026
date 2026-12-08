#!/bin/bash
# Quick health check: Milvus containers, backend API and GPU memory. Read-only.
STACK="${SEAPP_STACK:-seapp}"
docker ps -a --filter "name=${STACK}-" --format "{{.Names}}: {{.Status}}"
if curl -sf -o /dev/null "http://127.0.0.1:9090/api/health"; then
  echo "Backend: running on port 9090"
else
  echo "Backend: not reachable on 127.0.0.1:9090 (run this where the backend runs)"
fi
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader
