#!/bin/sh
# Keeps battery.js up to date so the clock page can show the real charge level.
# emergency.sh copies this to /tmp and runs it from there: a long-running process
# with files open on /mnt/us could get in the way of USB drive mode.

APP_DIR="${1:-/mnt/us/meishan}"
OUT="${APP_DIR}/battery.js"
# Seconds per percent with the radio off and on, kept so that the hours show at once after a restart.
RATE="${APP_DIR}/battery.rate"
UPTIME="/proc/uptime"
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

# Measures the pace, in seconds per percent, apart for the radio off (pace0) and on (pace1).
# drops holds "uptime:level" for each fall of the level, at most seven. The level is only a
# whole number, so three percent must be used before the pace means something. After a
# change of the radio or a charge the count starts anew with the next fall.
estimate()
{
	read -r up rest < "${UPTIME}"
	up="${up%%.*}"
	if [ "${charging}" = "1" ] || [ "${level}" -gt "${before:-100}" ] || [ "${radio}" != "${radio_before}" ] ; then
		drops=""
	elif [ -n "${before}" ] && [ "${level}" -lt "${before}" ] ; then
		drops="${drops} ${up}:${level}"
		set -- ${drops}
		[ $# -le 7 ] || shift
		drops="$*"
	fi
	before="${level}" radio_before="${radio}"
	set -- ${drops}
	[ $# -gt 0 ] || return 0
	since=$((up - ${1%%:*})) used=$((${1#*:} - level))
	[ "${used}" -ge 3 ] || return 0
	latest="${drops##* }"
	pace=$(((${latest%%:*} - ${1%%:*}) / used))
	# The level stays longer than before: less power is used now.
	[ "$((since / (used + 1)))" -le "${pace}" ] || pace=$((since / (used + 1)))
	if [ "${radio}" = "1" ] ; then pace1="${pace}" ; else pace0="${pace}" ; fi
	[ "${pace0},${pace1}" = "${saved}" ] || { echo "${pace0},${pace1}" > "${RATE}" ; saved="${pace0},${pace1}" ; }
}

# Hours left at a pace, -1 while it is not known yet.
hours() { if [ -n "$1" ] ; then echo $((level * $1 / 3600)) ; else echo -1 ; fi ; }

read_rate()
{
	saved="$(cat "${RATE}" 2>/dev/null)"
	pace0="${saved%%,*}" pace1="${saved#*,}"
	case "${pace0}" in *[!0-9]*|0*|???????*) pace0="" ;; esac
	case "${pace1}" in *[!0-9]*|0*|???????*) pace1="" ;; esac
}

last=""
written=0
before="" radio_before="" drops="" saved="" pace0="" pace1=""
while true ; do
	# In USB drive mode the app folder is not there; wait for it to come back. The cable
	# also charges, so the pace starts anew.
	if [ ! -f "${APP_DIR}/index.html" ] ; then
		before="" drops=""
	elif read_level ; then
		[ -n "${saved}" ] || read_rate
		radio=0
		! grep -q "'playing'" "${APP_DIR}/radio.js" 2>/dev/null || radio=1
		estimate
		left="$(hours "${pace0}"),$(hours "${pace1}")"
		now="$(date +%s)"
		age=$((now - written))
		if [ "${level},${charging},${left}" != "${last}" ] || [ "${age}" -ge "${REFRESH}" ] || [ "${age}" -lt 0 ] ; then
			if echo "battery(${level},${charging},${now},${left});" > "${OUT}.new" && mv "${OUT}.new" "${OUT}" ; then
				last="${level},${charging},${left}"
				written="${now}"
			fi
		fi
	fi
	sleep "${POLL}"
done
