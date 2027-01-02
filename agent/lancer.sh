#!/bin/sh
# Hermès peut hériter du Python système de macOS, trop ancien pour le prévol.
set -eu
case "$0" in
  */*) dossier=${0%/*} ;;
  *) dossier=. ;;
esac
for moteur in "$HOME/.hermes/hermes-agent/venv/bin/python" /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if "$moteur" -ISB -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    # Le Python embarqué de macOS peut avoir une liste de racines plus
    # ancienne que celle déjà fournie par certifi dans ce même environnement.
    # Aucune modification globale ni import du code des paquets du profil.
    if [ "${1-}" = analyser-mission ] && [ "$(uname -s)" = Darwin ] &&
       [ "$moteur" = "$HOME/.hermes/hermes-agent/venv/bin/python" ] &&
       [ -z "${SSL_CERT_FILE+x}${SSL_CERT_DIR+x}" ]; then
      version=$("$moteur" -ISB -c 'import sys; print("%d.%d" % sys.version_info[:2])')
      racines="${moteur%/bin/python}/lib/python$version/site-packages/certifi/cacert.pem"
      if [ -f "$racines" ] && [ -r "$racines" ] && [ ! -L "$racines" ]; then
        export SSL_CERT_FILE="$racines"
      fi
    fi
    exec "$moteur" -EsSB "$dossier/te.py" "$@"
  fi
done
echo "Arrêt avant mission. Aucun Python 3.11 ou plus récent disponible dans Hermès ou sur cet appareil." >&2
exit 1
