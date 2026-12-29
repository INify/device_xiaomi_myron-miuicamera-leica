#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/common.sh"
until [ "$(getprop sys.boot_completed)" = "1" ]; do
  sleep 2
done
log "service: re-applying camera toggles"
apply_toggles
ensure_extra_watermarks
