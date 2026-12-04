#!/usr/bin/env bash
set -euo pipefail

# Wait until VS Code Server is available
for i in {1..60}; do
    if command -v code >/dev/null 2>&1; then
        break
    fi
    sleep 2
done

if ! command -v code >/dev/null 2>&1; then
    echo "VS Code CLI not found."
    exit 1
fi

echo "Installing Python extensions..."

code --install-extension ms-python.python --force
code --install-extension ms-python.vscode-pylance --force

echo "Installed extensions:"
code --list-extensions | grep -E '^ms-python\.'