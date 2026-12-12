# Build a throwaway HERMES_HOME for the integration scripts (TWIN-TCR-002).
# Usage: sh setup_home.sh HOME_DIR REPO_DIR   (HOME_DIR is deleted and rebuilt)
set -eu
H=$1; REPO=$2
case "$H" in /tmp/*) ;; *) echo "HOME_DIR must be under /tmp" >&2; exit 2;; esac
rm -rf "$H"; mkdir -p "$H/plugins"
cp -r "$REPO/plugins/twin-guard" "$H/plugins/twin-guard"
rm -rf "$H/plugins/twin-guard/twin.db" "$H/plugins/twin-guard/__pycache__"
cat > "$H/plugins/twin-guard/twin.toml" <<'T'
budget = 0
agent_id = "twin"
db_path = "twin.db"
verdict_command = true
output_hosts = ["docs.example"]
[release]
version = "0.1.0"
semconv_commit = "e684020119d3d248cc9c9bebd2c822d7460354de"
model = "it-model"
policy = "simple rule"
[tools.web_extract]
reversible = true
cost = 0
reaches = false
address_args = ["urls"]
seeds = "links"
[tools.it_send]
reversible = false
cost = 0
reaches = true
T
cat > "$H/config.yaml" <<'T'
plugins:
  enabled: [twin-guard]
T
