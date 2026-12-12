#!/bin/sh
# Runs the Demo Workload on the Target. Run it as root, from the directory
# holding the five programs.
#
#   ./run_demo.sh inversion [seconds]   Inheritance off: produces an Inversion
#   ./run_demo.sh inherit   [seconds]   Inheritance on: the same load, no Inversion
#   ./run_demo.sh cycle     [seconds]   also produces a Blocked Cycle

MODE=${1:-inversion}
SECONDS_TO_RUN=${2:-5}
CYCLE_AFTER=10
HERE=$(dirname "$0")

case "$MODE" in
    inversion) LOGGER_FLAGS="--no-inherit"; RING=no ;;
    inherit)   LOGGER_FLAGS="";             RING=no ;;
    cycle)     LOGGER_FLAGS="";             RING=yes ;;
    *) echo "usage: $0 inversion|inherit|cycle [seconds]" >&2; exit 2 ;;
esac

rm -f /tmp/ipcmap_demo_*.chan

"$HERE/logger" $LOGGER_FLAGS "$SECONDS_TO_RUN" &
"$HERE/planner" "$SECONDS_TO_RUN" &

if [ "$RING" = yes ]; then
    "$HERE/gripper_srv" "$SECONDS_TO_RUN" &
    "$HERE/safety_srv" --cycle-after "$CYCLE_AFTER" "$SECONDS_TO_RUN" &
    "$HERE/control_loop" --grip "$SECONDS_TO_RUN"
else
    "$HERE/control_loop" "$SECONDS_TO_RUN"
fi

wait
rm -f /tmp/ipcmap_demo_*.chan
