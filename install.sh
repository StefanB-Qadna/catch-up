#!/usr/bin/env bash
set -euo pipefail

repo="StefanB-Qadna/catch-up"
ref="${CATCH_UP_REF:-main}"
base="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
dest="$base/skills/catch-up"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

curl -fsSL "https://codeload.github.com/$repo/tar.gz/$ref" | tar -xz -C "$tmp"
src="$(find "$tmp" -mindepth 3 -maxdepth 3 -type d -path '*/skills/catch-up')"
[ -n "$src" ] || { echo "install: skills/catch-up not found in $repo@$ref" >&2; exit 1; }

mkdir -p "$(dirname "$dest")"
rm -rf "$dest"
cp -R "$src" "$dest"
mkdir -p "$base/agents"
cp "$src/../../agents/pr-reviewer.md" "$base/agents/pr-reviewer.md"
echo "Installed /catch-up to $dest. Restart Claude Code to load it."
