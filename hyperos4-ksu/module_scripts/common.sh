#!/system/bin/sh
LOG="$MODDIR/last.log"

log() {
  echo "$(date '+%F %T') $*" >> "$LOG"
}

set_prop() {
  key="$1"
  val="$2"
  if [ -x /data/adb/ksu/bin/resetprop ]; then
    /data/adb/ksu/bin/resetprop "$key" "$val" >/dev/null 2>&1
  elif command -v resetprop >/dev/null 2>&1; then
    resetprop "$key" "$val" >/dev/null 2>&1
  else
    setprop "$key" "$val" >/dev/null 2>&1
  fi
  cur="$(getprop "$key")"
  if [ "$cur" = "$val" ]; then
    log "$key=$val ok"
  else
    log "$key=$val FAILED (getprop=$cur)"
  fi
}

apply_toggles() {
  # Camera settings -> 实验室选项 (Lab Options) tab
  set_prop camera.lab.options true
  # More modes -> 证件照 (ID Photo)
  set_prop camera.feature.isSupportIdPhoto true
  # Filter color palette (调色盘) + expanded parameters + save/import/share
  set_prop camera.feature.styleVersion 2
  # Xiaomi 17 Ultra by Leica / Leitzphone camera UI (includes 2:3 ratio & Leica red accents)
  set_prop ro.theme_customize LCC
}

ensure_extra_watermarks() {
  cam_data="/data/data/com.android.camera"
  wm_dir="$cam_data/files/watermarks"
  apk="/product/priv-app/MiuiCamera/MiuiCamera.apk"

  if [ ! -d "$cam_data" ]; then
    log "watermarks: skipped ($cam_data missing)"
    return 0
  fi
  if [ ! -f "$apk" ]; then
    log "watermarks: skipped ($apk missing)"
    return 0
  fi
  if [ ! -x /system/bin/unzip ]; then
    log "watermarks: skipped (/system/bin/unzip missing)"
    return 0
  fi

  # Check if all unlocked Leica + CN check-in/tag watermark packs are already present
  missing=0
  for rel in \
    leica/2 leica/88 leica/89 leica/90 leica/91 leica/92 leica/104 leica/111 \
    tag/9 tag/10 tag/11 tag/config.json tag/i18n.json tag/img_setting_base.webp
  do
    if [ ! -e "$wm_dir/$rel" ]; then
      missing=1
      break
    fi
  done

  if [ "$missing" -eq 0 ]; then
    log "watermarks: all unlocked assets already present"
    return 0
  fi

  tmp_dir="$MODDIR/.wm_tmp"
  rm -rf "$tmp_dir"
  mkdir -p "$tmp_dir" "$wm_dir/leica" "$wm_dir/tag"

  # Extract only the unlocked Leica/tag assets bundled inside MiuiCamera.apk
  /system/bin/unzip -n -q "$apk" \
    'assets/watermarks/leica/2/*' \
    'assets/watermarks/leica/88/*' \
    'assets/watermarks/leica/89/*' \
    'assets/watermarks/leica/90/*' \
    'assets/watermarks/leica/91/*' \
    'assets/watermarks/leica/92/*' \
    'assets/watermarks/leica/104/*' \
    'assets/watermarks/leica/111/*' \
    'assets/watermarks/tag/*' \
    -d "$tmp_dir" >/dev/null 2>&1

  if [ -d "$tmp_dir/assets/watermarks/leica" ]; then
    cp -rn "$tmp_dir/assets/watermarks/leica/"* "$wm_dir/leica/" 2>/dev/null || true
  fi
  if [ -d "$tmp_dir/assets/watermarks/tag" ]; then
    cp -rn "$tmp_dir/assets/watermarks/tag/"* "$wm_dir/tag/" 2>/dev/null || true
  fi
  rm -rf "$tmp_dir"

  uid_gid="$(stat -c '%u:%g' "$cam_data" 2>/dev/null)"
  ctx="$(stat -c '%C' "$cam_data" 2>/dev/null)"
  [ -z "$ctx" ] && ctx="u:object_r:privapp_data_file:s0"

  if [ -n "$uid_gid" ]; then
    chown -R "$uid_gid" "$wm_dir/leica" "$wm_dir/tag" 2>/dev/null || true
  fi
  find "$wm_dir/leica" "$wm_dir/tag" -type d -exec chmod 700 {} + 2>/dev/null || true
  find "$wm_dir/leica" "$wm_dir/tag" -type f -exec chmod 600 {} + 2>/dev/null || true
  chcon -R "$ctx" "$wm_dir/leica" "$wm_dir/tag" 2>/dev/null || true
  log "watermarks: unpacked missing unlocked assets (owner=${uid_gid:-unknown})"
}
