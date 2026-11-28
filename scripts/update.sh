#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
git pull --ff-only
docker compose config --quiet
docker compose up -d --build
docker compose ps
