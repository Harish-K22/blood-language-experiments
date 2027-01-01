W="$WORK_DIR"
. "$REPO/tools/env.sh"
export BLOOD_CACHE_DIR=/dev/shm/blood04/cache TMPDIR=/dev/shm/blood04tmp BLOOD_JOBS=2
cd "$W/blood-src"
echo "start $(date +%T)" > "$W/build_base.log"
( /usr/bin/time -v blood build --dev blood.drive.main -o /dev/shm/blood04/blood-base > "$W/build_base.out" 2> "$W/build_base.err"; echo "build rc=$? $(date +%T)" >> "$W/build_base.log" ) &
BP=$!
while kill -0 $BP 2>/dev/null; do
  SH=$(du -sm /dev/shm/blood04 2>/dev/null | cut -f1); USED=$(free -m | awk 'NR==2{print $3}')
  echo "$(date +%T) shm_MB=$SH used_MB=$USED" >> "$W/build_base.mon"
  if [ "${SH:-0}" -gt 3300 ] || [ "${USED:-0}" -gt 6400 ]; then echo "WATCHDOG kill shm=$SH used=$USED" >> "$W/build_base.log"; pkill -f "blood build --dev blood.drive.main"; fi
  sleep 5
done
echo FINISHED >> "$W/build_base.log"
