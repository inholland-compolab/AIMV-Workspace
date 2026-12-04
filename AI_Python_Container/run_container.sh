#!/usr/bin/env bash
# Starts the container (run ./build_container.sh once before).
#   ./run_container.sh                start in the background
#   ./run_container.sh -t             ... and open a shell inside it
#   ./run_container.sh --check        ... and run the GPU + GUI self-test
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

SERVICE=student

usage() {
    cat <<'USAGE'
Usage: ./run_container.sh [-t|--terminal] [-c|--check]

  -t, --terminal   open a bash shell in the container after starting it
  -c, --check      run the GPU + GUI self-test (check-gpu) inside the container
USAGE
}

die() { echo "ERROR: $*" >&2; exit 1; }

open_terminal=0
run_check=0
while [ $# -gt 0 ]; do
    case "$1" in
        -t|--terminal) open_terminal=1 ;;
        -c|--check)    run_check=1 ;;
        -h|--help)     usage; exit 0 ;;
        *)             usage >&2; exit 2 ;;
    esac
    shift
done

[ -f .env ] || die "No .env found - run ./build_container.sh first (it picks the GPU backend)."

# Native Linux: allow the container (root) to open windows on the host X server.
# Not needed on WSL2, where WSLg provides the display.
if ! grep -qi microsoft /proc/version 2>/dev/null && [ -n "${DISPLAY:-}" ]; then
    if command -v xhost >/dev/null 2>&1; then
        xhost +SI:localuser:root >/dev/null 2>&1 \
            || echo "WARNING: 'xhost' failed; GUI windows from the container may not open." >&2
    else
        echo "WARNING: 'xhost' not found (package x11-xserver-utils); GUI windows may not open." >&2
    fi
fi

container_state() {   # prints e.g. "running healthy" / "running starting" / "exited"
    docker inspect -f '{{.State.Status}}{{if .State.Health}} {{.State.Health.Status}}{{end}}' "$1"
}

wait_until_ready() {
    local cid state logs_pid=""
    cid="$(docker compose ps -q "$SERVICE")"
    [ -n "$cid" ] || die "service '$SERVICE' did not start (see: docker compose logs $SERVICE)."

    [ "$(container_state "$cid")" = "running healthy" ] && return 0

    # Stop the background log follower, including any child process it started.
    stop_follower() {
        pkill -P "$logs_pid" 2>/dev/null || true
        kill "$logs_pid" 2>/dev/null || true
        wait "$logs_pid" 2>/dev/null || true
    }

    echo "Waiting for the Python environment (the first start downloads several GB) ..."
    docker compose logs --follow --no-log-prefix --since "$start_ts" "$SERVICE" &
    logs_pid=$!
    trap 'stop_follower; exit 130' INT TERM

    while true; do
        state="$(container_state "$cid")"
        case "$state" in
            "running healthy") break ;;
            running*)          sleep 2 ;;
            *)
                stop_follower
                die "the container stopped while starting (state: $state). See: docker compose logs $SERVICE"
                ;;
        esac
    done

    stop_follower
    trap - INT TERM
}

start_ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
docker compose up -d
wait_until_ready
echo "Container is ready."

[ "$run_check" -eq 1 ] && docker compose exec "$SERVICE" check-gpu
if [ "$open_terminal" -eq 1 ]; then
    echo "Opening container terminal..."
    exec docker compose exec "$SERVICE" bash
fi
exit 0
