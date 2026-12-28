#!/bin/sh
# Keeps battery.js up to date so the clock page can show the real charge level.
# emergency.sh copies this to /tmp and runs it from there: a long-running process
# with files open on /mnt/us could get in the way of USB drive mode.

APP_DIR="${1:-/mnt/us/meishan}"
OUT="${APP_DIR}/battery.js"
PIDFILE="/tmp/meishan-battery.pid"
POLL=300
# Rewrite at least this often, so the page can tell a live value from an old one.
REFRESH=3600

cd / || exit 1
if [ -f "${PIDFILE}" ] && kill -0 "$(cat "${PIDFILE}")" 2>/dev/null ; then
	exit 0
fi
echo $$ > "${PIDFILE}"

read_level()
{
	level="$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null)"
	[ -n "${level}" ] || level="$(gasgauge-info -c 2>/dev/null)"
	level="${level%%%*}"
	case "${level}" in
		''|*[!0-9]*) return 1 ;;
	esac
	[ "${level}" -le 100 ] || return 1
	charging="$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)"
	[ "${charging}" = "1" ] || charging=0
}

last=""
written=0
while true ; do
	# In USB drive mode the app folder is not there; wait for it to come back.
	if [ -f "${APP_DIR}/index.html" ] && read_level ; then
		now="$(date +%s)"
		age=$((now - written))
		if [ "${level},${charging}" != "${last}" ] || [ "${age}" -ge "${REFRESH}" ] || [ "${age}" -lt 0 ] ; then
			if echo "battery(${level},${charging},${now});" > "${OUT}.new" && mv "${OUT}.new" "${OUT}" ; then
				last="${level},${charging}"
				written="${now}"
			fi
		fi
	fi
	sleep "${POLL}"
done
