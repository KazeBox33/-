#!/usr/bin/env bash
set -euo pipefail

mkdir -p certs
openssl req \
  -x509 \
  -newkey rsa:2048 \
  -nodes \
  -keyout certs/server.key \
  -out certs/server.crt \
  -days 7 \
  -subj /CN=localhost

echo "created certs/server.crt and certs/server.key"
