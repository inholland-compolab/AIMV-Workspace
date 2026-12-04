#!/usr/bin/env bash

set -e

echo
echo "Checking Docker WSL Integration..."

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker: NOT AVAILABLE"
    echo "WSL integration is likely disabled."
    exit 1
fi

echo "Docker binary found."

if docker info >/dev/null 2>&1; then
    echo "Docker daemon reachable."

    docker info --format '{{.ServerVersion}}' 2>/dev/null

    echo
    echo "Integration: ENABLED"
    exit 0
fi

echo
echo "Docker binary exists but daemon is unreachable."
echo "Docker Desktop may not be running."
exit 2