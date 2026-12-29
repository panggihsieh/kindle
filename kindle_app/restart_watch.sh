#!/bin/sh
# Keep the foreground clock awake, reopen it if its page process dies, and restart once
# after an update. The computer leaves a file named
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

# Watch the clock's own page process. The system log is saved before anything is
# reopened, because reopening alone would hide why the page ended.
# page.log             one line per event
# page-crash.1-3.log   the process was gone while the clock was still in front
# page-closed.log      it ended with another app in front, such as Home (last one only)
PROC=/proc
SYSLOG=/var/log/messages
KEPT=/tmp/meishan-page.log

page_note()
{
    echo "$(date '+%m-%d %H:%M:%S') $*" >> "$APP_DIR/page.log"
}

# True for a running mesquite that shows the clock. A dead one has no command line.
is_clock()
{
    line=""
    { read -r line < "$PROC/$1/cmdline"; } 2>/dev/null
    case "$line" in *"$APP_ID"*) return 0 ;; esac
    return 1
}

# The browser and the store are mesquite pages too.
find_page()
{
    page=""
    for candidate in $(pidof mesquite); do
        if is_clock "$candidate"; then page="$candidate"; return; fi
    done
    return 1
}

look()
{
    front="$(lipc-get-prop "$MANAGER" activeApp 2>/dev/null)"
    state="$(lipc-get-prop "$POWER" state 2>/dev/null)"
}

# Keep it in /tmp first: the page may have ended because USB drive mode is starting.
keep_log()
{
    {
        echo "$(date '+%m-%d %H:%M:%S') $1 front=$front power=$state memory=$rss"
        awk '/^(MemFree|Buffers|Cached):/' "$PROC/meminfo"
        echo "== dmesg"
        dmesg | tail -n 60
        echo "== messages"
        tail -n 100 "$SYSLOG"
    } > "$KEPT" 2>&1
}

store_log()
{
    { echo "== messages when saved"; tail -n 40 "$SYSLOG"; } >> "$KEPT" 2>&1
    if [ "$1" = crash ]; then
        for n in 2 1; do
            [ ! -f "$APP_DIR/page-crash.$n.log" ] || mv -f "$APP_DIR/page-crash.$n.log" "$APP_DIR/page-crash.$((n + 1)).log"
        done
        cp "$KEPT" "$APP_DIR/page-crash.1.log"
    else
        cp "$KEPT" "$APP_DIR/page-closed.log"
    fi
    sync
}

reopen()
{
    now="$(date +%s)"
    if [ $((now - first)) -ge 3600 ] || [ "$now" -lt "$first" ]; then
        first="$now" tries=0
    fi
    if [ "$tries" -ge 3 ]; then
        [ "$tries" -gt 3 ] || page_note "reopened 3 times within an hour, waiting"
        tries=4
        return
    fi
    tries=$((tries + 1))
    lipc-set-prop "$MANAGER" start "app://$APP_ID"
    page_note "reopening, try $tries rc=$?"
    sleep 10
    find_page && return
    # The app manager may take the dead clock for open. Go through Home, unless
    # the user has opened something else in the meantime.
    look
    [ "$front" = "$APP_ID" ] && [ "$state" = active ] || return
    lipc-set-prop "$MANAGER" start app://com.lab126.booklet.home
    sleep 3
    look
    case "$front" in "$APP_ID"|com.lab126.booklet.home|com.lab126.home) ;; *) return ;; esac
    lipc-set-prop "$MANAGER" start "app://$APP_ID"
    page_note "reopening through Home rc=$?"
    sleep 10
    find_page
}

watch_page()
{
    page="" known=0 lost="" missing=0 ticks=0 rss="" first=0 tries=0
    page_note "watch started"
    while true; do
        sleep 1
        ticks=$((ticks + 1))
        if [ -n "$page" ]; then
            if is_clock "$page"; then
                [ $((ticks % 30)) -ne 0 ] || rss="$(awk '/^VmRSS/ { print $2 "K" }' "$PROC/$page/status" 2>/dev/null)"
                continue
            fi
            look
            keep_log "page process $page ended"
            lost="page process $page ended, front=$front power=$state memory=$rss"
            page="" missing=0 ticks=0
            continue
        fi
        [ $((ticks % 5)) -eq 0 ] || continue
        # Lent to a computer: the system closes the page itself.
        if [ ! -f "$APP_DIR/index.html" ]; then
            lost="" missing=0
            continue
        fi
        if find_page; then
            if [ -n "$lost" ]; then
                store_log closed
                page_note "$lost; the system opened it again as $page"
            fi
            [ "$known" = 1 ] || page_note "watching page process $page"
            known=1 lost="" missing=0
            [ "$tries" -le 3 ] || tries=3
            continue
        fi
        look
        [ -n "$front" ] || continue
        if [ "$front" != "$APP_ID" ] || [ "$state" != active ]; then
            if [ -n "$lost" ]; then
                store_log closed
                page_note "$lost; now front=$front power=$state, not reopened"
            fi
            lost="" missing=0
            continue
        fi
        # The clock is in front without its process. Act only when this lasts, and
        # only if its process could be recognised before.
        [ "$known" = 1 ] || continue
        missing=$((missing + 1))
        [ "$missing" -ge 2 ] || continue
        if [ "$tries" -le 3 ]; then
            [ -n "$lost" ] || keep_log "clock in front without a page process"
            store_log crash
            page_note "${lost:-clock in front without a page process}"
        fi
        lost="" missing=0
        reopen
        if [ -n "$page" ]; then
            page_note "clock is back as $page"
        elif [ "$tries" -le 3 ]; then
            look
            page_note "clock is not back, front=$front power=$state"
        fi
    done
}

case "${3:-updates}" in
    power) PIDFILE=/tmp/meishan-power.pid ;;
    page) PIDFILE=/tmp/meishan-page.pid ;;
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
if [ "$3" = page ]; then
    watch_page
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
