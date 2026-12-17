#!/bin/bash
# Pour chaque NAS : mode assistant -> installe DSM ; DSM non configuré -> nom + compte admin.
cd "$(dirname "$0")"
pat="dsm/DSM_DS220+_90080.pat"; login="techadmin"; pwfile="admin_password.txt"
ips="2 3 4 6 7 8"
declare -A inst last
end=$(( $(date +%s) + 3300 ))
log(){ echo "$(date +%H:%M:%S) $*"; }
while [ $(date +%s) -lt $end ]; do
  n=0
  for h in $ips; do
    ip="172.20.100.$h"; name="TECH_NAS_0$h"
    st=$(curl -sS -m 4 "http://$ip:5000/webman/get_state.cgi" 2>/dev/null | grep -oE '"status": "[^"]*"' | cut -d'"' -f4)
    if [ -n "$st" ]; then
      state="assistant:$st"
    else
      page=$(curl -sS -m 5 "http://$ip:5000/" 2>/dev/null)
      title=$(echo "$page" | grep -oE "<title>[^<&]*" | sed 's/<title>//')
      if [ -z "$title" ]; then state="injoignable"
      elif echo "$page" | grep -q "logined-default-admin"; then state="dsm-non-configure"
      elif [ "$title" = "$name" ] && echo "$page" | grep -q "v=90080"; then state="pret"
      else state="ancien-dsm:$title"; fi
    fi
    [ "$state" != "${last[$h]:-}" ] && log "$ip : $state"
    last[$h]="$state"
    case "$state" in
      assistant:not_install|assistant:sys_crash)
        if [ -z "${inst[$h]:-}" ]; then
          inst[$h]=1
          ( ./install_dsm.sh "$ip" "$pat" 2>&1 | while read -r l; do log "[$ip] $l"; done ) &
        fi ;;
      assistant:*) : ;;
      dsm-non-configure)
        inst[$h]=""
        out=$(python3 setup_admin.py "$ip" "$name" "$login" "$pwfile" 2>&1)
        log "[$ip] $(echo "$out" | tail -1)"
        echo "$out" | grep -q ECHEC && echo "$out" | sed "s/^/         /" ;;
      pret) inst[$h]=""; n=$((n+1)) ;;
      injoignable) : ;;
      *) inst[$h]="" ;;
    esac
  done
  [ $n -eq 6 ] && { log "LES 6 NAS SONT PRETS"; break; }
  sleep 6
done
wait
log "fin du guetteur"
