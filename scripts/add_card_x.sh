#!/usr/bin/env bash
# Uso: add_card_x.sh "<titulo>" "<descricao>"
# Cria card no board "demo", raia owner, status human (aparece em Needs you), com prefixo [X].
set -euo pipefail
case "${1:-}" in -h|--help|"") echo "uso: $0 \"titulo\" \"descricao\"" >&2; exit 2;; esac
[ $# -ge 1 ] || { echo "uso: $0 \"titulo\" \"descricao\"" >&2; exit 2; }
: "${VPS_SSH_KEY:?defina VPS_SSH_KEY com o caminho da chave SSH da VPS}"
: "${VPS_HOST:?defina VPS_HOST com o endereço da VPS}"
VPS_USER=${VPS_USER:-root}
KEY_SRC=$VPS_SSH_KEY
K=$(mktemp); trap 'rm -f "$K"' EXIT
install -m600 "$KEY_SRC" "$K"
PAYLOAD=$(python3 -c 'import json,sys,base64;print(base64.b64encode(json.dumps({"t":"[X] "+sys.argv[1],"d":sys.argv[2] if len(sys.argv)>2 else ""}).encode()).decode())' "$1" "${2:-}")
ssh -i "$K" -o StrictHostKeyChecking=no -o ConnectTimeout=15 -o BatchMode=yes "$VPS_USER@$VPS_HOST" \
 "runuser -u akdemo -- bash -c 'cd /opt/akdemo; set -a; . ./.env; set +a; python3 -c \"
import json,base64,subprocess,sys
p=json.loads(base64.b64decode(sys.argv[1]))
sys.exit(subprocess.call([\\\"./venv/bin/agent-kanban\\\",\\\"add\\\",\\\"--board\\\",\\\"demo\\\",\\\"--lane\\\",\\\"owner\\\",\\\"--status\\\",\\\"human\\\",\\\"--by\\\",\\\"sales\\\",\\\"--json\\\",\\\"--desc\\\",p[\\\"d\\\"],p[\\\"t\\\"]]))
\" $PAYLOAD'"
