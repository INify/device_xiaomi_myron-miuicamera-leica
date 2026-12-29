#!/system/bin/sh
MODDIR=${0%/*}
. "$MODDIR/common.sh"
: > "$LOG"
log "post-fs-data: applying camera toggles"
apply_toggles
