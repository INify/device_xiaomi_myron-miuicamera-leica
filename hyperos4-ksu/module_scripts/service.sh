#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/common.sh"
until [ "$(getprop sys.boot_completed)" = "1" ]; do
  sleep 2
done
log "service: re-applying camera toggles"
apply_toggles
# Wait for FBE unlock so /data/data/com.android.camera is accessible (max 60s)
waited=0
while [ ! -d /data/data/com.android.camera ] && [ "$waited" -lt 60 ]; do
  sleep 2
  waited=$((waited + 2))
done
ensure_extra_watermarks
