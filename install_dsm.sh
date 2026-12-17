#!/bin/bash
# Installe DSM sur un NAS Synology en mode "assistant d'installation" (status not_install)
# Usage : install_dsm.sh <ip> <fichier.pat>
set -u
ip="$1"; pat="$2"
st=$(curl -sS -m 8 "http://$ip:5000/webman/get_state.cgi" | grep -oE '"status": "[^"]*"' | cut -d'"' -f4)
case "$st" in
  not_install|sys_crash) ;;
  *) echo "$ip : état '$st', installation refusée (attendu not_install ou sys_crash)"; exit 1 ;;
esac
curl -sS -m 8 -X POST "http://$ip:5000/webman/lock_check.cgi?_dc=$(date +%s%3N)" | grep -q '"success": true' || { echo "$ip : verrou d'installation occupé"; exit 1; }
echo "$ip : envoi de $(basename "$pat")..."
curl -sS -m 900 -F "filename=@$pat;type=application/octet-stream" \
  "http://$ip:5000/webman/install.cgi?upload=true&status=$st&localinstallreq=false&utctime=$(date +%s)&_dc=$(date +%s%3N)"
echo
