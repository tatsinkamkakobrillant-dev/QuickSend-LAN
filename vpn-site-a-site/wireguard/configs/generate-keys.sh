#!/usr/bin/env bash
# Génération de clés WireGuard - modèle non exécuté
# Exécuter sur une machine Linux disposant de wireguard-tools.
set -euo pipefail
umask 077
wg genkey | tee server_private.key | wg pubkey > server_public.key
wg genkey | tee client_private.key | wg pubkey > client_public.key
echo "== Server =="; cat server_private.key; cat server_public.key
echo "== Client =="; cat client_private.key; cat client_public.key
