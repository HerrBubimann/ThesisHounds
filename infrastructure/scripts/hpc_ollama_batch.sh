#!/bin/bash
# Batch inference inside one SLURM job (started by `hpc_run.py infer`).
#
#   hpc_ollama_batch.sh MODELS REPEATS [PROMPTS_FILE]
#   MODELS: comma separated Ollama tags, e.g. qwen3:8b,mistral:7b
#
# Ollama runs only for the lifetime of this job, bound to 127.0.0.1 on the compute
# node, and is stopped on exit. No long-running server, nothing reachable from outside.
# Binary and model weights are cached in the NFS home and reused by later jobs.
set -uo pipefail

OLLAMA_VERSION=0.40.18
OLLAMA_SHA256=b82649006cb5b54ed1237fa2d1a26a7f939a4fd03150033759acbff7ff315adf
OLLAMA_URL="https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-amd64.tar.zst"

models_csv="${1:?Modelle fehlen}"
repeats="${2:-1}"
prompts="${3:-}"
out="${TH_OUTPUT_DIR:?TH_OUTPUT_DIR fehlt}"
cache="$HOME/${TH_REMOTE_DIR:-thesishounds}/ollama"
install_dir="$cache/$OLLAMA_VERSION"
ollama="$install_dir/bin/ollama"

log() { echo "[thesishounds] $*"; }
fail() { echo "[thesishounds] FEHLER: $*" >&2; exit "${2:-1}"; }

mkdir -p "$cache/models" "$out"

# --- 1. Install the pinned Ollama release once (checksum verified, lock for parallel jobs)
if [ ! -x "$ollama" ]; then
  exec 9>"$cache/.install.lock"
  flock 9
  if [ ! -x "$ollama" ]; then
    log "lade Ollama $OLLAMA_VERSION (einmalig, ca. 1,6 GB) ..."
    tmp=$(mktemp -d "$cache/.download.XXXXXX")
    curl -fsSL --retry 3 -o "$tmp/ollama.tar.zst" "$OLLAMA_URL" \
      || { rm -rf "$tmp"; fail "Download von Ollama fehlgeschlagen" 30; }
    echo "$OLLAMA_SHA256  $tmp/ollama.tar.zst" | sha256sum -c --quiet - \
      || { rm -rf "$tmp"; fail "Prüfsumme von Ollama stimmt nicht" 31; }
    mkdir "$tmp/x"
    zstd -dcq "$tmp/ollama.tar.zst" | tar -x -C "$tmp/x" \
      || { rm -rf "$tmp"; fail "Entpacken von Ollama fehlgeschlagen" 32; }
    [ -x "$tmp/x/bin/ollama" ] || { rm -rf "$tmp"; fail "bin/ollama fehlt im Archiv" 32; }
    mv "$tmp/x" "$install_dir"
    rm -rf "$tmp"
  fi
  flock -u 9
fi

# --- 2. Start the job-local server on loopback; always stop it on exit
port=$((20000 + ${SLURM_JOB_ID:-$$} % 20000))
export OLLAMA_HOST="127.0.0.1:$port"
export OLLAMA_MODELS="$cache/models"
export OLLAMA_KEEP_ALIVE=30m
export OLLAMA_NUM_PARALLEL=1
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_NO_CLOUD=1
base_url="http://$OLLAMA_HOST"

"$ollama" serve >"$out/ollama.log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null; wait "$server" 2>/dev/null' EXIT

for _ in $(seq 1 120); do
  curl -sf "$base_url/api/version" >/dev/null && break
  kill -0 "$server" 2>/dev/null || fail "Ollama ist beim Start abgestürzt (siehe output/ollama.log)" 33
  sleep 1
done
curl -sf "$base_url/api/version" >/dev/null || fail "Ollama antwortet nicht (siehe output/ollama.log)" 33
log "Ollama $OLLAMA_VERSION läuft job-lokal auf $OLLAMA_HOST"
grep -iE "inference compute|no compatible GPUs" "$out/ollama.log" | head -4 | sed 's/^/[ollama] /'

# --- 3. Pull missing models into the shared cache (lock: parallel jobs share it)
IFS=',' read -r -a models <<<"$models_csv"
exec 8>"$cache/.models.lock"
flock 8
for model in "${models[@]}"; do
  if "$ollama" show "$model" >/dev/null 2>&1; then
    log "Modell $model bereits im Cache"
  else
    log "lade Modell $model (einmalig) ..."
    "$ollama" pull "$model" >>"$out/ollama-pull.log" 2>&1 \
      || fail "Modell $model konnte nicht geladen werden (siehe output/ollama-pull.log)" 34
  fi
done
flock -u 8

# --- 4. Run the batch
args=(--host "$base_url" --models "${models[@]}" --repeats "$repeats" --output "$out")
[ -n "$prompts" ] && args+=(--prompts "$prompts")
python infrastructure/scripts/hpc_batch_inference.py "${args[@]}"
rc=$?
grep -iE "offload|layers.*gpu|CUDA" "$out/ollama.log" | tail -3 | sed 's/^/[ollama] /'
exit "$rc"
