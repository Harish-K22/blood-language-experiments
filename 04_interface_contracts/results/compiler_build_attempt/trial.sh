W="$WORK_DIR"
. "$REPO/tools/env.sh"
mkdir -p /dev/shm/blood04 /dev/shm/blood04tmp; chmod 700 /dev/shm/blood04 /dev/shm/blood04tmp; export BLOOD_CACHE_DIR=/dev/shm/blood04/cache TMPDIR=/dev/shm/blood04tmp BLOOD_JOBS=2; mkdir -p $BLOOD_CACHE_DIR; chmod 700 $BLOOD_CACHE_DIR
cd "$W/blood-src"
( while true; do free -m | awk 'NR==2{print strftime("%T"), "used_MB="$3}' >> "$W/mem.log"; sleep 5; done ) &
MP=$!
/usr/bin/time -v blood load --stage-only . > "$W/load.out" 2> "$W/load.err"; echo "load rc=$?" >> "$W/trial.log"
/usr/bin/time -v blood check compiler/own/sig/ > "$W/check1.out" 2> "$W/check1.err"; echo "check rc=$?" >> "$W/trial.log"
kill $MP; echo DONE >> "$W/trial.log"
