# Build a throwaway HERMES_HOME for the integration scripts (TWIN-TCR-002).
# Run the scripts with TWIN_GUARD_TEST_HOME=1: a home under /tmp is owned by the
# test user, so twin-guard's guard-file check (review H3) is relaxed to a warning.
# Usage: sh setup_home.sh HOME_DIR REPO_DIR [MODEL]   (HOME_DIR is deleted and rebuilt)
# MODEL (default it-model) is the release model. With a real model, every Hermes
# side task ("auxiliary") is pinned to the same model and provider, so none falls
# back to a paid default (TWIN-TCR-003).
set -eu
H=$1; REPO=$2; MODEL=${3:-it-model}
case "$H" in /tmp/*) ;; *) echo "HOME_DIR must be under /tmp" >&2; exit 2;; esac
rm -rf "$H"; mkdir -p "$H/plugins" "$H/data"
cp -r "$REPO/plugins/twin-guard" "$H/plugins/twin-guard"
rm -rf "$H/plugins/twin-guard/twin.db" "$H/plugins/twin-guard/__pycache__"
cat > "$H/plugins/twin-guard/twin.toml" <<T
budget = 0
agent_id = "twin"
db_path = "$H/data/twin.db"
verdict_command = true
output_hosts = ["docs.example"]
link_hosts = ["docs.example"]
redact_names = ["Alex Example"]
[release]
version = "0.1.0"
semconv_commit = "e684020119d3d248cc9c9bebd2c822d7460354de"
model = "$MODEL"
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
[tools.it_note]
reversible = true
cost = 0
reaches = false
[tools.memory]
reversible = true
cost = 0
reaches = false
[tools.skill_manage]
reversible = true
cost = 0
reaches = false
T
cat > "$H/config.yaml" <<'T'
plugins:
  enabled: [twin-guard]
compression:
  enabled: false
T
# Write approval on and curator off (TWIN-TDD-001 2.11, W1 A, W2 B); twin-guard checks.
# Nudges stay 0 here so scripts are deterministic; the twin itself may leave them on.
printf 'memory:\n  nudge_interval: 0\n  write_approval: true\n  user_profile_enabled: false\nskills:\n  creation_nudge_interval: 0\n  write_approval: true\ncurator:\n  enabled: false\n' >> "$H/config.yaml"
# Side tasks that skip middleware stay off (TWIN-TDD-001 R2); twin-guard checks.
echo "auxiliary:" >> "$H/config.yaml"
printf '  title_generation:\n    enabled: false\n' >> "$H/config.yaml"
if [ "$MODEL" != it-model ]; then
  for t in vision web_extract compression skills_hub approval mcp \
           memory_query_rewrite tts_audio_tags triage_specifier kanban_decomposer \
           profile_describer goal_judge curator monitor background_review \
           moa_reference moa_aggregator; do
    printf '  %s:\n    provider: kilocode\n    model: "%s"\n' "$t" "$MODEL" >> "$H/config.yaml"
  done
fi
