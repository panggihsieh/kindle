#!/bin/sh
# Keep the foreground clock awake and restart once after an update. The computer leaves a file named
# "restart" in the app folder, and this sees it when the USB cable is unplugged.
# emergency.sh runs a copy from /tmp so no file stays open on the USB storage.

APP_DIR="${1:-/mnt/us/meishan}"
KEEP_AWAKE="${2:-1}"
APP_ID=com.meishan.clock
POWER=com.lab126.powerd
MANAGER=com.lab126.appmgrd
FLAG="${APP_DIR}/restart"
PIDFILE="/tmp/meishan-restart.pid"

# Keep LIPC calls out of the restart worker. A stalled power query must
# not prevent an update from being noticed after the USB volume returns.
trap '' HUP
PATH=/sbin:/usr/sbin:/bin:/usr/bin:$PATH
cd / || exit 1

restart_note()
{
    echo "$(date '+%m-%d %H:%M:%S') pid=$$ $*" >> "$APP_DIR/restart.log"
}

watch_updates()
{
    # Only an update present at initial boot is already served by this boot.
    if [ -f "$FLAG" ]; then
        rm -f "$FLAG" || return 1
        restart_note "cleared boot marker"
    fi
    restart_note "watch started"
    offline=0
    ticks=0
    while true; do
        sleep 5
        if [ ! -f "$APP_DIR/index.html" ]; then
            offline=1
            continue
        fi
        if [ "$offline" = 1 ]; then
            restart_note "USB storage returned"
            offline=0
        fi
        ticks=$((ticks + 1))
        if [ "$ticks" -ge 120 ]; then
            restart_note "alive"
            ticks=0
        fi
        [ -f "$FLAG" ] || continue
        # Claim exactly once before invoking reboot. Never retry a failed
        # reboot automatically or process a pending firmware installer.
        for package in "$APP_DIR"/../*.[Bb][Ii][Nn]; do
            if [ -f "$package" ]; then
                restart_note "blocked by firmware installer"
                return 1
            fi
        done
        if ! rm -f "$FLAG" || [ -f "$FLAG" ]; then
            restart_note "cannot clear marker"
            continue
        fi
        restart_note "requesting reboot"
        sync
        [ -f "$APP_DIR/index.html" ] || continue
        reboot
        rc=$?
        restart_note "reboot returned rc=$rc"
    done
}

case "${3:-updates}" in
    power) PIDFILE=/tmp/meishan-power.pid ;;
    updates) ;;
    *) exit 2 ;;
esac
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    exit 0
fi
echo $$ > "$PIDFILE"
if [ "${3:-updates}" = updates ]; then
    watch_updates
    exit $?
fi

owned=0
clock_visible=0
resume_clock=0
last_check=0
last_event=""

# Keep USB storage free between checks. Log transitions, not every poll.
note()
{
	[ "$1" != "$last_event" ] || return
	last_event="$1"
	echo "$(date '+%m-%d %H:%M:%S') $1" >> "${APP_DIR}/power.log"
}

check_display()
{
	now="$(date +%s)"
	# A suspend can freeze this loop before it sees the screensaver.
	if [ "$clock_visible" = 1 ] && [ $((now - last_check)) -gt 75 ]; then
		resume_clock=1
	fi
	last_check="$now"
	state="$(lipc-get-prop "$POWER" state 2>/dev/null)"
	case "$state" in
		active|'') ;;
		*)
			[ "$clock_visible" = 1 ] && resume_clock=1
			note "power=$state clock=$clock_visible"
			return ;;
	esac
	active="$(lipc-get-prop "$MANAGER" activeApp 2>/dev/null)"
	[ -n "$active" ] || { note 'activeApp unavailable'; return; }
	if [ "$active" = "$APP_ID" ]; then
		clock_visible=1
		resume_clock=0
		inhibit="$(lipc-get-prop "$POWER" preventScreenSaver 2>/dev/null)"
		if [ "$inhibit" != 1 ]; then
			if lipc-set-prop "$POWER" -i preventScreenSaver 1; then
				owned=1
				inhibit="$(lipc-get-prop "$POWER" preventScreenSaver 2>/dev/null)"
			fi
		fi
		# Reset the idle timer too, including after firmware clears its inhibit.
		lipc-set-prop "$POWER" -i touchScreenSaverTimeout 1
		note "clock power=${state:-unknown} prevent=${inhibit:-unknown} timer_rc=$?"
		return
	fi

	# Never wake a sleeping device or take over a book or the Wi-Fi settings.
	# Only restore a clock that was foreground before sleep/USB, once.
	case "$active" in
		com.lab126.booklet.home|com.lab126.home)
			if [ "$resume_clock" = 1 ] && [ "$state" = active ]; then
				resume_clock=0
				clock_visible=0
				lipc-set-prop "$MANAGER" start "app://${APP_ID}"
				note "restore clock rc=$?"
				return
			fi ;;
	esac
	clock_visible=0
	resume_clock=0
	if [ "$owned" = 1 ]; then
		lipc-set-prop "$POWER" -i preventScreenSaver 0 && owned=0
	fi
	note "clock left foreground inhibit_owned=$owned"
}

while true ; do
	sleep 30
	# The app folder is not visible while the storage is lent to a computer.
	if [ ! -f "${APP_DIR}/index.html" ]; then
		[ "$clock_visible" = 1 ] && resume_clock=1
		continue
	fi
    if [ "$KEEP_AWAKE" = 1 ]; then
        check_display
    fi
done
