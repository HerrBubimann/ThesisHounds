#!/bin/bash
# ThesisHounds on-demand vLLM job (submitted by infrastructure/scripts/hpc_serve.py).
#
# One job per user and session; PUBLIC/synthetic pilot inference only. The job
#   1. reads and deletes the per-session API key file,
#   2. checks engine version, Unix-socket support and free GPU memory,
#   3. hashes the model snapshot on the node (attestation for the local registry check),
#   4. serves vLLM ONLY on a Unix socket in a private node-local directory (0700, /tmp),
#   5. ends itself when the client stops renewing its lease (idle) or at the SLURM limit.
# No downloads, no TCP listener, no request/response logging, no content in the NFS home.
# The vLLM flag placeholder below is replaced with the shared profile from hpc_native_batch.py.
set -uo pipefail
umask 077

: "${TH_SERVE_DIR:?}" "${TH_KEY_FILE:?}" "${TH_ENGINE_BIN:?}" "${TH_MODEL_PATH:?}"
: "${TH_MODEL_NAME:?}" "${TH_MIN_FREE_MIB:?}" "${TH_IDLE_SECONDS:?}" "${TH_STARTUP_TIMEOUT:?}"
: "${TH_VLLM_VERSION:?}" "${SLURM_JOB_ID:?}"

job="$SLURM_JOB_ID"
node="$(hostname -s)"
state="$TH_SERVE_DIR/state-$job.json"
lease="$TH_SERVE_DIR/lease-$job"
run="/tmp/th-serve-$(id -u)-$job"
sock="$run/vllm.sock"
model_root=""
phase_now="STARTING"
reason=""
pid=""

expand() {
    case "$1" in
        "~/"*) printf '%s' "$HOME/${1#\~/}" ;;
        *) printf '%s' "$1" ;;
    esac
}

write_state() {
    # All values are validated codes, digits or checked paths; no free text.
    phase_now="$1"
    reason="${2:-}"
    printf '{"job_id":"%s","node":"%s","phase":"%s","reason":"%s","socket":"%s","model_root":"%s","updated":%s}\n' \
        "$job" "$node" "$phase_now" "$reason" "$sock" "$model_root" "$(date +%s)" >"$state.tmp" &&
        mv -f "$state.tmp" "$state"
    echo "[thesishounds] $(date -Is) $phase_now $reason"
}

stop_engine() {
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        kill -TERM -- "-$pid" 2>/dev/null
        for _ in $(seq 1 20); do
            kill -0 "$pid" 2>/dev/null || break
            sleep 1
        done
        kill -KILL -- "-$pid" 2>/dev/null
        wait "$pid" 2>/dev/null
    fi
    pid=""
}

finish() {
    local code=$?
    stop_engine
    rm -rf "$run"
    rm -f "$TH_KEY_FILE" "$lease"
    rmdir "$(dirname "$TH_KEY_FILE")" 2>/dev/null
    if [ "$phase_now" != "FAILED" ]; then
        write_state STOPPED "${reason:-ENDED}"
    fi
    exit "$code"
}

fail() {
    write_state FAILED "$1"
    exit "${2:-35}"
}

trap finish EXIT
trap 'reason="TIME_LIMIT_OR_CANCELLED"; exit 143' TERM INT

write_state STARTING

key="$(cat "$TH_KEY_FILE" 2>/dev/null)"
rm -f "$TH_KEY_FILE"
rmdir "$(dirname "$TH_KEY_FILE")" 2>/dev/null
[[ "$key" =~ ^[A-Za-z0-9_-]{16,200}$ ]] || fail KEY_MISSING

engine="$(expand "$TH_ENGINE_BIN")"
[ -x "$engine" ] || fail ENGINE_MISSING
model_root="$(readlink -f "$(expand "$TH_MODEL_PATH")")"
[[ "$model_root" =~ ^/[A-Za-z0-9._/-]+$ ]] || fail MODEL_PATH_INVALID
[ -f "$model_root/config.json" ] || fail MODEL_MISSING
command -v curl >/dev/null || fail CURL_MISSING
command -v python3 >/dev/null || fail PYTHON_MISSING
mkdir -m 700 "$run" || fail RUN_DIR_FAILED
mkdir -m 700 "$run/home" "$run/cache"

version="$(HOME="$run/home" XDG_CACHE_HOME="$run/cache" "$engine" --version 2>/dev/null | tail -n 1)"
[ "$version" = "$TH_VLLM_VERSION" ] || fail ENGINE_VERSION_MISMATCH
HOME="$run/home" XDG_CACHE_HOME="$run/cache" "$engine" serve --help=all 2>/dev/null |
    grep -q -- '--uds' || fail ENGINE_UDS_UNSUPPORTED

gpu="$(nvidia-smi --query-gpu=memory.free,memory.total --format=csv,noheader,nounits 2>/dev/null | head -n 1 | tr -d ' ')"
free="${gpu%%,*}"
total="${gpu##*,}"
[[ "$free" =~ ^[0-9]+$ && "$total" =~ ^[0-9]+$ ]] || fail GPU_NOT_VISIBLE
# vLLM itself needs gpu-memory-utilization (0.65) of the total memory to be free.
needed=$((total * 65 / 100))
[ "$needed" -ge "$TH_MIN_FREE_MIB" ] || needed="$TH_MIN_FREE_MIB"
# Logged so a shared GPU (e.g. services outside SLURM) is diagnosable afterwards.
echo "[thesishounds] GPU free ${free} MiB of ${total} MiB, needed ${needed} MiB"
[ "$free" -ge "$needed" ] || fail GPU_MEMORY_INSUFFICIENT

write_state ATTESTING
python3 - "$model_root" >"$TH_SERVE_DIR/attestation-$job.json.tmp" <<'PY' || fail ATTESTATION_FAILED
import hashlib
import json
import os
import sys

root = sys.argv[1]
files = {}
for base, dirs, names in os.walk(root, followlinks=False):
    for name in dirs + names:
        if os.path.islink(os.path.join(base, name)):
            raise SystemExit("symlink in model snapshot")
    for name in names:
        path = os.path.join(base, name)
        digest = hashlib.sha256()
        with open(path, "rb") as stream:
            for chunk in iter(lambda: stream.read(8 << 20), b""):
                digest.update(chunk)
        files[os.path.relpath(path, root).replace(os.sep, "/")] = digest.hexdigest()
json.dump({"root": root, "files": files}, sys.stdout, sort_keys=True)
PY
mv -f "$TH_SERVE_DIR/attestation-$job.json.tmp" "$TH_SERVE_DIR/attestation-$job.json"

printf 'Authorization: Bearer %s\n' "$key" >"$run/auth-header"

write_state LOADING
# Clean environment: no proxies or foreign tokens, offline hub, caches on the node only.
# No runtime kernel compilation: the FlashInfer sampler JIT needs a matching nvcc
# toolkit, which the node lacks (measured 16.12.2026); vLLM's own sampler is used.
setsid env -i \
    PATH="$(dirname "$engine"):/usr/bin:/bin" \
    HOME="$run/home" \
    CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-}" \
    HF_HOME="$run/cache/huggingface" \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 \
    DO_NOT_TRACK=1 VLLM_NO_USAGE_STATS=1 OTEL_SDK_DISABLED=true \
    VLLM_USE_FLASHINFER_SAMPLER=0 \
    VLLM_CACHE_ROOT="$run/cache/vllm" TRITON_CACHE_DIR="$run/cache/triton" \
    XDG_CACHE_HOME="$run/cache" VLLM_API_KEY="$key" \
    "$engine" serve "$model_root" --uds "$sock" --served-model-name "$TH_MODEL_NAME" \
    @VLLM_FLAGS@ >"$TH_SERVE_DIR/vllm-$job.log" 2>&1 &
pid=$!
unset key

deadline=$(($(date +%s) + TH_STARTUP_TIMEOUT))
while :; do
    kill -0 "$pid" 2>/dev/null || fail ENGINE_EXITED
    if [ -S "$sock" ] && curl -fsS -m 5 --unix-socket "$sock" -H "@$run/auth-header" \
        http://localhost/v1/models 2>/dev/null | grep -qF "\"$TH_MODEL_NAME\""; then
        break
    fi
    [ "$(date +%s)" -lt "$deadline" ] || fail STARTUP_TIMEOUT
    sleep 3
done

write_state READY
last_lease=""
idle_since=$(date +%s)
watch="${TH_WATCH_SECONDS:-15}"
[[ "$watch" =~ ^[0-9]{1,3}$ ]] || watch=15
while kill -0 "$pid" 2>/dev/null; do
    sleep "$watch"
    current="$(cat "$lease" 2>/dev/null)"
    if [ "$current" != "$last_lease" ]; then
        last_lease="$current"
        idle_since=$(date +%s)
    fi
    if [ $(($(date +%s) - idle_since)) -ge "$TH_IDLE_SECONDS" ]; then
        reason="IDLE_TIMEOUT"
        exit 0
    fi
done
fail ENGINE_EXITED
