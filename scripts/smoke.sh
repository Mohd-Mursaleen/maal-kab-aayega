#!/usr/bin/env bash
set -euo pipefail

curl -fsS http://localhost:3000/api/health
curl -fsS http://localhost:3000/ | grep -q "Maal Kab Aayega"
