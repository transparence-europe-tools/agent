#!/bin/sh
# Hermès peut hériter du Python système de macOS, trop ancien pour le prévol.
set -eu
case "$0" in
  */*) dossier=${0%/*} ;;
  *) dossier=. ;;
esac
for moteur in "$HOME/.hermes/hermes-agent/venv/bin/python" /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if "$moteur" -ISB -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    exec "$moteur" -EsSB "$dossier/te.py" "$@"
  fi
done
echo "Arrêt avant mission. Aucun Python 3.11 ou plus récent disponible dans Hermès ou sur cet appareil." >&2
exit 1
