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

cd / || exit 1
if [ -f "${PIDFILE}" ] && kill -0 "$(cat "${PIDFILE}")" 2>/dev/null ; then
	exit 0
fi
echo $$ > "${PIDFILE}"

# A flag that is already here at boot has been served by this boot. Dropping it
# without restarting also makes a restart loop impossible.
rm -f "${FLAG}"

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
	if [ -f "${FLAG}" ] ; then
		rm -f "${FLAG}"
		sync
		if [ ! -f "${FLAG}" ] ; then
			reboot
			exit 0
		fi
	elif [ "$KEEP_AWAKE" = 1 ]; then
		check_display
	fi
done
