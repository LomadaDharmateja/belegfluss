#!/usr/bin/env sh
# Write the workflows of the local n8n (compose.automation.yaml) back to automation/n8n/workflows/.
# One file per workflow, named after it; volatile fields (timestamps, version IDs, the instance's
# meta data) are dropped, so a diff shows only real changes. Review the diff before committing.
set -eu
cd "$(dirname "$0")/../.."
container="$(docker compose -f compose.yaml -f compose.automation.yaml ps -q automation)"
[ -n "$container" ] || { echo "The automation service isn't running." >&2; exit 1; }

docker exec -u node "$container" sh -c 'rm -rf /tmp/export && n8n export:workflow --all --separate --output=/tmp/export/' >/dev/null
rm -rf .n8n-export && docker cp "$container:/tmp/export" .n8n-export
python="$(command -v python3 || command -v python)"
"$python" - <<'PY'
import json, pathlib, re
keep = ("id", "name", "active", "nodes", "connections", "settings", "pinData")
target = pathlib.Path("automation/n8n/workflows")
for source in sorted(pathlib.Path(".n8n-export").glob("*.json")):
    workflow = json.loads(source.read_text(encoding="utf-8"))
    clean = {key: workflow[key] for key in keep if key in workflow}
    clean["active"] = False  # the image publishes every workflow at build time
    name = re.sub(r"[^a-z0-9-]+", "-", workflow["name"].lower()).strip("-")
    path = target / f"{name}.json"
    path.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {path}")
PY
rm -rf .n8n-export
