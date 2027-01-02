#!/bin/sh
# Plays the radio and the alarms for the clock page.
#
# The page stores a command in its localStorage; this reads it with sqlite3 and
# answers through radio.js:
#   play,<station>,<volume>,<stamp>[,<timer>]
#                                      same stamp again: only change volume and timer
#   stop | test | birds | insects      stop, or play a local sound once
#   quiet                              end a ringing alarm; the radio carries on
# Alarms are stored as "<hourly><sound>,<volume>,<alarm>,<alarm>,<alarm>":
#   hourly 0 off, 1 from 07:00 to 22:00, 2 all day; sound b birds (i, insects, is an
#   old setting and plays birds too);
#   alarm HHMM, sound, 1 on or 0 off, for example 0630b1.
# The timer limits how long the radio plays: "work" is only in work hours (it waits and
# goes on by itself), 1 to 4 stops it after that many hours.
# While nothing plays, this script looks for commands less often and lets Wi-Fi sleep.
# Only stations listed in stations.txt can be played.
# emergency.sh runs a copy from /tmp so no file stays open on the USB storage.

APP_DIR="${1:-/mnt/us/meishan}"
DB="${2:-/mnt/us/.active_content_sandbox/meishan/resource/LocalStorage/file__0.localstorage}"
TMP="/tmp/meishan-radio"
FIFO="${TMP}/pipe"
GSTLOG="${TMP}/gst.log"
STAT="${TMP}/stat"
UPTIME="/proc/uptime"
PCM="/proc/asound/card0/pcm0p/sub0/status"
SPEAKER="/sys/devices/system/wm8962_codec_diags_volume/wm8962_codec_diags_volume0/wm8962_codec_diags_volume"
HEADSET="/sys/devices/system/wm8962_headset/wm8962_headset0/wm8962_headset"
# 1 switches Wi-Fi off while the clock is shown and nothing plays, 0 leaves it alone.
SAVE_WIFI=1
# Exists while this script keeps Wi-Fi off. Not on the USB storage, and it survives a
# restart, so that Wi-Fi never stays off for good.
WIFI_MARK="/var/local/meishan-wifi-off"

mkdir -p "${TMP}" && cd / || exit 1
if [ -f "${TMP}/pid" ] && kill -0 "$(cat "${TMP}/pid")" 2>/dev/null ; then
	exit 0
fi
echo $$ > "${TMP}/pid"
cp "${APP_DIR}/stations.txt" "${TMP}/stations" || exit 1
cp "${APP_DIR}"/*.mp3 "${TMP}/"
# Rust player (radio_stream/): limits memory and replaces curl plus the shell pipeline
# below. If it cannot run on this system, the old way of playing is used.
engine=""
if [ -f "${APP_DIR}/radio-stream" ] ; then
	cp "${APP_DIR}/radio-stream" "${TMP}/radio-stream" && chmod 755 "${TMP}/radio-stream" &&
		{ "${TMP}/radio-stream" --check > "${TMP}/check" 2>/dev/null < /dev/null & }
	# Never wait for ever: the alarms need this script too.
	check_pid=$! waited=0
	while kill -0 "${check_pid}" 2>/dev/null && [ "${waited}" -lt 8 ] ; do
		sleep 1
		waited=$((waited + 1))
	done
	kill -9 "${check_pid}" 2>/dev/null
	[ "$(cat "${TMP}/check" 2>/dev/null)" != "ok" ] || engine="${TMP}/radio-stream"
fi
total="$(grep -c http "${TMP}/stations")"

want="stop" station=0 volume=55 stamp=0          # want: stop, play, wait (for work hours) or
                                                 # ring (a local sound)
sound="" ringing="" level=0 resume="" alarms=""  # level: volume of the current sound
source_pid="" player_pid="" ticks=0 fails=0 heard="" reported="" DUMP="" frozen=""
title="" timer="" until="" worked=""              # until: uptime at which the timer ends
manual=""                                         # 1: chosen by hand outside work hours
active="" fallback=""                             # active: the Rust player is in use now
up=0 wifi_off="" net_wait=0 pending=""            # see "Wi-Fi sleep"

log() { echo "$(date '+%m-%d %H:%M:%S') $*" >> "${APP_DIR}/radio.log" ; }

report()
{
	news="$1,${station},${stamp}" before="${reported%,*}"
	[ "${news},${title}" = "${reported}" ] && return
	echo "radioStatus('$1',${station},${stamp});radioTitle('${title}');" > "${APP_DIR}/radio.new" &&
		mv -f "${APP_DIR}/radio.new" "${APP_DIR}/radio.js" &&
		reported="${news},${title}"
	# A new title alone needs no line in the log.
	[ "${news}" = "${before}" ] || log "$1 station=${station} volume=${level}"
}

# Current programme or song from the Rust player, percent-encoded. The text comes from
# the station, so nothing but those characters may get into the page's script.
read_title()
{
	title=""
	[ ! -f "${STAT}.title" ] || read -r title < "${STAT}.title"
	case "${title}" in *[!A-Za-z0-9%.-]*) title="" ;; esac
}

# Seconds since the page last showed a sign of life (every 30 s while playing).
page_age()
{
	beat="$(read_value msbeat)"
	case "${beat}" in ''|*[!0-9]*) echo "?" ;; *) echo $(($(date +%s) - beat)) ;; esac
}

# Notes once when the page stops, and once when it is back.
check_page()
{
	age="$(page_age)"
	[ "${age}" != "?" ] || return
	if [ "${age}" -gt 90 ] ; then
		[ -z "${frozen}" ] || return
		frozen=1
		log_memory "page silent for ${age}s, front app $(lipc-get-prop com.lab126.appmgrd activeApp 2>/dev/null), "
	elif [ -n "${frozen}" ] ; then
		frozen=""
		log "page is back"
	fi
}

# Keeps the last three logs in which a station was started. After a crash they show
# what happened before it, even if the Kindle was restarted more than once.
rotate_log()
{
	grep -q connecting "${APP_DIR}/radio.log" 2>/dev/null || return
	for n in 2 1 ; do
		[ ! -f "${APP_DIR}/radio.${n}.log" ] || mv -f "${APP_DIR}/radio.${n}.log" "${APP_DIR}/radio.$((n + 1)).log"
	done
	mv -f "${APP_DIR}/radio.log" "${APP_DIR}/radio.1.log"
}

# Logs the memory figures and writes them to the disk at once: in a crash, lines that
# are still waiting in memory would be lost.
log_memory()
{
	[ "$(wc -c < "${APP_DIR}/radio.log")" -lt 500000 ] || rotate_log
	log "$1$(memory)"
	sync
}

# Free memory, the clock page's memory and the player's own figures.
memory()
{
	echo "memory $(awk '/^(MemTotal|MemFree|Buffers|Cached|Mapped|Active\(file\)|Inactive\(file\)):/ { printf "%s%sK ", $1, $2 }' /proc/meminfo)page:$(
		awk '/^VmRSS/ { print $2 "K" }' "/proc/$(pidof mesquite | cut -d ' ' -f 1)/status" 2>/dev/null
	) seen:$(page_age)s players:$(pidof curl gst-launch-0.10 | wc -w) load:$(cut -d ' ' -f 1 /proc/loadavg) $(cat "${STAT}" 2>/dev/null)"
}

# ---- Segmented (HLS) stations ----

# Prints every 188-byte MPEG-TS packet as one line of octal bytes, "z107z100...".
dump()
{
	case "${DUMP}" in
		*hexdump) ${DUMP} -v -e '188/1 "z%03o" "\n"' ;;
		*od) ${DUMP} -v -b | awk '{ for (i = 2; i <= NF; i++) { l = l "z" $i; if (++n == 188) { print l; l = ""; n = 0 } } }' ;;
		# Lists only the bytes that are not zero, with their position.
		cmp) cmp -l - /dev/zero 2>/dev/null | awk '
			function put(s) { l = l "z" s; if (++n == 188) { print l; l = ""; n = 0 } }
			{ while (++at < $1) put("000"); put(sprintf("%03d", $2)) }
			END { while (n > 0) put("000") }' ;;
	esac
}

# Reads MPEG-TS and writes only its AAC audio: awk keeps the audio part of every
# packet and printf turns it back into bytes. The Kindle has no other tool for this.
ts_audio()
{
	dump | awk '
		function byte(i, s) {
			s = substr($0, 4 * i + 2, 3)
			return substr(s, 1, 1) * 64 + substr(s, 2, 1) * 8 + substr(s, 3, 1)
		}
		substr($0, 1, 4) == "z107" {
			b = byte(1); id = (b % 32) * 256 + byte(2); start = int(b / 64) % 2
			if (pid != "" && id != pid) next
			a = int(byte(3) / 16) % 4; at = 4
			if (a == 0 || a == 2) next
			if (a == 3) at = 5 + byte(4)
			if (start) {
				if (substr($0, 4 * at + 1, 12) != "z000z000z001") next
				if (pid == "") {
					b = byte(at + 3)
					if (b < 192 || b > 223) next
					pid = id
				}
				at += 9 + byte(at + 8)
			}
			if (pid != "" && at < 188) print "printf %b \"" substr($0, 4 * at + 1) "\""
		}' | tr z '\\' | sh
}

# Picks the first tool that really converts a small sample packet.
pick_dump()
{
	for DUMP in hexdump "busybox hexdump" od "busybox od" cmp ; do
		size="$({ printf 'G@\001\020\000\000\001\300\000\000\200\000\000' ; printf '%175s' '' | tr ' ' A ; } |
			ts_audio 2>/dev/null | tr -d -c A | wc -c)"
		[ "$((size))" -ne 175 ] || return
	done
	DUMP=""
}

# Full address of a playlist entry; the stations also serve these over plain HTTP.
address()
{
	case "$1" in
		http://*) echo "$1" ;;
		https://*) echo "http://${1#https://}" ;;
		*) echo "${list%/*}/$1" ;;
	esac
}

# Follows a segmented station and writes its audio as one stream.
hls_source()
{
	set -f
	list="$1" next="" idle=0
	while [ "${idle}" -lt 12 ] ; do
		idle=$((idle + 1))
		text="$(curl -sL -m 10 "${list}" | tr -d '\r')"
		entries="$(echo "${text}" | grep -v '^#' | grep .)"
		case "${text}" in *EXT-X-STREAM-INF*)
			list="$(address "$(echo "${entries}" | head -n 1)")"
			continue
		;; esac
		number="$(echo "${text}" | sed -n 's/^#EXT-X-MEDIA-SEQUENCE: *//p')"
		case "${number}" in ''|*[!0-9]*) sleep 2 ; continue ;; esac
		end=$((number + $(echo "${entries}" | wc -l)))
		# Start three parts back, also when the station restarts its numbering.
		if [ -z "${next}" ] || [ "${next}" -gt "${end}" ] ; then
			next=$((end - 3))
		fi
		for entry in ${entries} ; do
			if [ "${number}" -ge "${next}" ] ; then
				curl -sL -m 30 "$(address "${entry}")" | ts_audio
				idle=0 next=$((number + 1))
			fi
			number=$((number + 1))
		done
		sleep 2
	done
}

# ---- Player ----

stop_player()
{
	for pid in ${source_pid} ${player_pid} ; do
		kill -9 "${pid}" 2>/dev/null
		wait "${pid}" 2>/dev/null
	done
	source_pid="" player_pid="" title="" pending=""
	rm -f "${STAT}.title"
}

start_player()
{
	stop_player
	ticks=0 heard="" silent=0 active=""
	rm -f "${STAT}"
	if [ -n "${engine}" ] && [ -z "${fallback}" ] && [ "${want}" != "ring" ] ; then
		active=1
		url="$(sed -n "$((station + 1))p" "${TMP}/stations")"
		scale=""
		[ -w "${SPEAKER}" ] || scale="$((level / 100)).$(printf '%04d' $((level * level % 10000)))"
		"${engine}" "${url}" "${STAT}" ${scale} < /dev/null > "${GSTLOG}" 2>&1 &
		player_pid=$!
		return
	fi
	rm -f "${FIFO}"
	mkfifo "${FIFO}" 2>/dev/null || mknod "${FIFO}" p
	if [ "${want}" = "ring" ] ; then
		cat "${TMP}/${sound}.mp3" > "${FIFO}" 2>/dev/null &
	else
		url="$(sed -n "$((station + 1))p" "${TMP}/stations")"
		case "${url}" in
			*.m3u8) hls_source "${url}" > "${FIFO}" 2>/dev/null & ;;
			*) curl -fsSL --connect-timeout 8 --speed-limit 100 --speed-time 12 "${url}" > "${FIFO}" 2>/dev/null & ;;
		esac
	fi
	source_pid=$!
	# Without the driver's volume file the player itself has to lower the volume.
	scale=""
	[ -w "${SPEAKER}" ] || scale="! volume volume=$((level / 100)).$(printf '%04d' $((level * level % 10000)))"
	gst-launch-0.10 fdsrc fd=0 ! queue max-size-bytes=524288 max-size-buffers=0 max-size-time=0 \
		! decodebin ! audioconvert ! audioresample ${scale} ! alsasink \
		< "${FIFO}" > "${GSTLOG}" 2>&1 &
	player_pid=$!
}

# True once sound is really going to the sound card.
sounding()
{
	if [ -f "${PCM}" ] ; then
		grep -q RUNNING "${PCM}"
	else
		[ "${ticks}" -ge 5 ]
	fi
}

# Sets the speaker from the page's 0-100: 2 dB per 5%, 0 is silent.
# amixer changes the number but not the sound: this kernel's driver leaves out the
# "update now" bit (0x100). The driver's own volume file takes complete values, in
# hex: headphone left/right, speaker left/right, DAC (ignored).
# With headphones plugged in the driver has muted the speaker; leave that alone.
set_speaker()
{
	[ -w "${SPEAKER}" ] || return
	[ "$(cat "${HEADSET}" 2>/dev/null)" != "1" ] || return
	gain=0
	[ "$1" -eq 0 ] || gain=$((121 - (100 - $1) * 2 / 5))
	gain="$(printf '%x' $((256 + gain)))"
	echo "100 100 ${gain} ${gain} c0" > "${SPEAKER}"
}

set_volume()
{
	level="$1"
	set_speaker "${level}"
}

go_idle()
{
	stop_player
	want="stop" resume=""
	set_speaker 100
}

play_station()
{
	if [ "${timer}" = "work" ] ; then
		if work_time ; then
			manual=""
		elif [ -z "${manual}" ] ; then
			go_idle
			want="wait"
			report waiting
			return
		fi
	fi
	want="play" fails=0 resume="" reconnect=0 fallback="" title=""
	# A zero hardware gain can leave the codec silent after restoring volume.
	if [ "${volume}" -eq 0 ]; then
		stop_player
		level=0
		report muted
		return
	fi
	set_volume "${volume}"
	wake_wifi "radio"
	report connecting
	log_memory
	if [ -z "${engine}${DUMP}" ] && sed -n "$((station + 1))p" "${TMP}/stations" | grep -q m3u8 ; then
		go_idle
		report failed
		return
	fi
	if [ "${net_wait:-0}" -gt 0 ] ; then
		# The main loop starts the player as soon as there is a connection.
		stop_player
		pending=1
		return
	fi
	start_player
}

# ring <file> <volume> <state shown on the page>
ring()
{
	want="ring" sound="$1" ringing="$3" fails=0
	set_volume "$2"
	start_player
}

end_ring()
{
	if [ -n "${resume}" ] ; then
		play_station
	else
		go_idle
		report stopped
	fi
}

# ---- Timer ----

# Monday to Friday, 08:00-12:00 and 13:30-17:00. The page shows the same hours.
work_time()
{
	case "$(date '+%w%H%M')" in
		[1-5]0[89]??|[1-5]1[01]??|[1-5]13[3-5]?|[1-5]1[4-6]??) return 0 ;;
	esac
	return 1
}

# Counts from now, unless the same timer is already running. The uptime is used because
# the clock can be set while the radio plays.
set_timer()
{
	case "$1" in work|[1-4]) ;; *) set -- "" ;; esac
	read -r up rest < "${UPTIME}"
	up="${up%%.*}"
	[ "$1" != "${timer}" ] || [ -z "${until}" ] || [ "${up}" -ge "${until}" ] || return 0
	[ "$1" = "${timer}" ] || manual=""
	timer="$1" until="" worked=""
	case "$1" in [1-4]) until=$((up + $1 * 3600)) ;; esac
}

# Work hours can only begin or end with a new minute.
check_timer()
{
	case "${want}" in play|wait) ;; *) return ;; esac
	case "${timer}" in
		work)
			[ "${checked}" != "${worked}" ] || return
			worked="${checked}"
			if work_time ; then
				# From here on the end of work hours counts again.
				manual=""
				[ "${want}" = "wait" ] || return
			else
				[ "${want}" = "play" ] && [ -z "${manual}" ] || return
			fi
			log "timer: work hours changed"
			play_station ;;
		[1-4])
			read -r up rest < "${UPTIME}"
			up="${up%%.*}"
			[ "${up}" -ge "${until}" ] || return
			log "timer: stopped after ${timer} h"
			go_idle
			report stopped ;;
	esac
}

# ---- Wi-Fi sleep ----
#
# Wi-Fi sleeps when the clock is in front and nothing has played for two minutes, also
# while the radio waits for work hours. It comes back for the radio, two minutes before
# work hours begin, once an hour for the weather, and when another app is opened.
# wifi_off: 1 while this script keeps it off. net_wait: seconds left for it to connect.

wireless() { lipc-set-prop com.lab126.cmd wirelessEnable "$1" > /dev/null 2>&1 ; }

online()
{
	case "$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)" in
		CONNECTED) return 0 ;;
		'') awk '$2 == "00000000" { found = 1 } END { exit !found }' /proc/net/route 2>/dev/null ;;
		*) return 1 ;;
	esac
}

sleep_wifi()
{
	# Without the mark nothing would switch it on again after a crash.
	{ echo 1 > "${WIFI_MARK}" ; } 2>/dev/null || return 0
	wireless 0
	wifi_off=1 bars=-1 window="" net_wait=0 rejoined=0
	look_at=$((up + 30)) weather_at=$((up + 3600)) wifi_at="${up}"
	log "wifi off"
}

# wake_wifi <reason for the log>
wake_wifi()
{
	[ -n "${wifi_off:-}" ] || return 0
	wireless 1
	rm -f "${WIFI_MARK}"
	wifi_off="" net_wait=60 idle_since="${up}" wifi_at="${up}"
	log "wifi on: $1"
}

# Once a second after Wi-Fi was switched on, until it is connected.
check_net()
{
	[ "${net_wait}" -gt 0 ] || return 0
	net_wait=$((net_wait - 1))
	if online ; then
		log "wifi connected, $((60 - net_wait)) s"
		net_wait=0 wifi_at="${up}"
		return
	fi
	case "${net_wait}" in
		# It does not always come back by itself: switch it off and on once more.
		30) wireless 0 ;;
		27) wireless 1 ;;
		0) log "wifi not connected" ;;
	esac
}

# The two minutes before work hours. "checked" is the current minute.
work_soon()
{
	case "${checked}" in 075[89]|132[89]) ;; *) return 1 ;; esac
	case "$(date +%w)" in [1-5]) return 0 ;; esac
	return 1
}

manage_wifi()
{
	[ "${SAVE_WIFI}" = 1 ] || return 0
	case "${want}" in
		play) idle_since="" window="" ; return ;;
		ring) return ;;
		wait) if work_soon ; then wake_wifi "work hours" ; idle_since="${up}" ; return ; fi ;;
	esac
	if [ -n "${wifi_off}" ] ; then
		if [ "${up}" -ge "${weather_at}" ] ; then
			wake_wifi "weather"
			window="${up}" fetched_before="${fetched}"
			return
		fi
		[ "${up}" -ge "${look_at}" ] || return 0
		look_at=$((up + 30))
		front="$(lipc-get-prop com.lab126.appmgrd activeApp 2>/dev/null)"
		if [ -n "${front}" ] && [ "${front}" != com.meishan.clock ] ; then
			wake_wifi "${front}"
		elif [ "${bars}" -ge 1 ] ; then
			# Some firmware joins the network again by itself.
			rejoined=$((rejoined + 1))
			[ "${rejoined}" -gt 1 ] || log "wifi came back by itself"
			wireless 0
		fi
		return
	fi
	[ -n "${idle_since}" ] || idle_since="${up}"
	if [ -n "${window}" ] ; then
		# The page notes when it has received the forecast.
		[ "${fetched}" != "${fetched_before}" ] || [ $((up - window)) -ge 180 ] || return 0
	else
		[ $((up - idle_since)) -ge 120 ] || return 0
	fi
	[ "${up}" -ge "${look_at}" ] || return 0
	look_at=$((up + 10))
	[ "${wifi_return}" = off ] || { idle_since="${up}" ; return ; }
	if [ "$(lipc-get-prop com.lab126.appmgrd activeApp 2>/dev/null)" != com.meishan.clock ] ; then
		idle_since="${up}" window=""
		return
	fi
	# Never switch off what does not work now, nor take over the user's airplane mode.
	online || return 0
	[ "$(lipc-get-prop com.lab126.cmd wirelessEnable 2>/dev/null)" != 0 ] || return 0
	sleep_wifi
}

# ---- Alarms ----

check_alarms()
{
	minute="$(date +%H%M)"
	[ "${minute}" != "${checked}" ] || return
	checked="${minute}"
	fresh="$(read_value msalarm)"
	alarms="${fresh:-${alarms}}"
	old_ifs="${IFS}" ; IFS=,
	set -f ; set -- ${alarms} ; set +f
	IFS="${old_ifs}"
	case "$2" in ''|*[!0-9]*|0?*|????*) return ;; esac
	[ "$2" -le 100 ] || return
	file=""
	case "$1,${minute}" in
		2[bi],??00|1[bi],0[7-9]00|1[bi],1?00|1[bi],2[0-2]00) file="birds-short" ;;
	esac
	for alarm in "$3" "$4" "$5" ; do
		case "${alarm}" in
			"${minute}"[bi]1) file="birds" ;;
		esac
	done
	[ -n "${file}" ] || return
	case "${want}" in play|wait) resume=1 ;; esac
	log "alarm ${minute} ${file}"
	ring "${file}" "$2" alarm
}

# ---- Commands from the page ----

read_value() { sqlite3 "${DB}" "SELECT value FROM ItemTable WHERE key='$1';" 2>/dev/null ; }

# Everything the main loop looks for, with a single start of sqlite3.
read_page()
{
	line="$(sqlite3 "${DB}" "SELECT (SELECT value FROM ItemTable WHERE key='mswifi'),
		(SELECT value FROM ItemTable WHERE key='msfetched'),
		(SELECT value FROM ItemTable WHERE key='msradio');" 2>/dev/null)"
	# Nothing was read, for example because the page was writing.
	case "${line}" in *'|'*'|'*) ;; *) command="" wifi_request="" ; return ;; esac
	wifi_request="${line%%|*}" line="${line#*|}"
	fetched="${line%%|*}" command="${line#*|}"
}

handle()
{
	set -f
	old_ifs="${IFS}" ; IFS=,
	set -- $1
	IFS="${old_ifs}"
	set +f
	case "$2$3$4" in ''|*[!0-9]*) return ;; esac
	[ -n "$2" ] && [ -n "$3" ] && [ -n "$4" ] || return
	case "$2" in 0?*) return ;; esac
	case "$3" in 0?*) return ;; esac
	[ "$2" -lt "${total}" ] && [ "$3" -le 100 ] || return
	if [ "$1,$2,$4" = "play,${station},${stamp}" ] ; then
		# The timer has just stopped this play: a volume change must not start it again.
		[ "${want}" != "stop" ] || return
		volume="$3"
		set_timer "${5:-}"
		if [ "${want}" = "ring" ] && [ -n "${resume}" ] ; then
			return
		elif [ "${want}" = "play" ] ; then
			if [ "${volume}" -eq 0 ] || [ "${level}" -eq 0 ]; then
				play_station
				return
			fi
			[ "${volume}" -ne "${level}" ] || return
			set_volume "${volume}"
			[ -w "${SPEAKER}" ] || start_player
			log "volume=${volume} speaker=$(cat "${SPEAKER}" 2>&1)"
			return
		fi
	fi
	case "$1" in
		play)
			# Another station, chosen by hand or after a failure, keeps the time left.
			case "${want},${resume},${reported%%,*}" in
				play,*|ring,1,*|stop,,failed) ;;
				*) until="" manual="" ;;
			esac
			station="$2" volume="$3" stamp="$4"
			set_timer "${5:-}"
			[ "${6:-}" != "now" ] || manual=1
			play_station ;;
		stop)
			station="$2" stamp="$4"
			go_idle
			report stopped ;;
		test|birds|insects)
			station="$2" stamp="$4" resume=""
			file="$1-short"
			[ "$1" != "test" ] || file="test"
			ring "${file}" "$3" testing
			report connecting ;;
		quiet)
			[ "${want}" != "ring" ] || end_ring ;;
	esac
}

# ---- Main loop ----

rotate_log
echo "$(date '+%m-%d %H:%M:%S') ready, ${total} stations, player ${engine:-shell}" > "${APP_DIR}/radio.log"
log_memory
pick_dump
log "tool for segmented stations: ${DUMP:-none} (openssl: $(command -v openssl), perl: $(command -v perl))"
# Never start by itself after a restart: skip the stored command and this minute.
wifi_status()
{
	# Wireless Extensions reports either signed dBm or an unsigned byte.
	bars="$(awk 'NR>2 && $1 !~ /^lo:/ {
		db=int($4); if(db>127) db-=256
		print (db==0 && int($3)==0 ? 0 : db>=0 || db < -110 ? -1 : db>=-55 ? 3 : db>=-70 ? 2 : 1)
		exit
	}' /proc/net/wireless 2>/dev/null)"
	# The last value is 1 while Wi-Fi sleeps.
	echo "wifiStatus(${bars:=-1},$(date +%s),${wifi_off:-0});" > "${APP_DIR}/wifi.js.new" &&
		mv "${APP_DIR}/wifi.js.new" "${APP_DIR}/wifi.js"
}

# Arm only after observing Settings, never on the fallback Home screen.
wifi_return=off
open_wifi()
{
    wifi_return=off
	# Use the registered system settings app. Credentials stay in Kindle OS.
	settings="$(sqlite3 /var/local/appreg.db "SELECT handlerId FROM properties WHERE handlerId IN ('com.lab126.booklet.settings','com.lab126.settings') LIMIT 1;")"
	lipc-set-prop com.lab126.appmgrd start "app://${settings:-com.lab126.booklet.home}" || return
    wifi_return=opening
    wifi_ticks=10
}

check_wifi_return()
{
    [ "$wifi_return" != off ] || return
    if [ ! -f "$APP_DIR/index.html" ]; then
        wifi_return=off
        return
    fi
    if [ "$wifi_return" = opening ]; then
        wifi_ticks=$((wifi_ticks - 1))
        if [ "$wifi_ticks" -lt 0 ]; then wifi_return=off; return; fi
    fi
    case "$(lipc-get-prop com.lab126.appmgrd activeApp 2>/dev/null)" in
        com.lab126.booklet.settings|com.lab126.settings)
            wifi_return=settings ;;
        com.lab126.booklet.home|com.lab126.home)
            [ "$wifi_return" = settings ] || return
            wifi_return=off
            [ "$(lipc-get-prop com.lab126.powerd state 2>/dev/null)" = active ] || return
            lipc-set-prop com.lab126.appmgrd start app://com.meishan.clock ;;
        com.meishan.clock)
            [ "$wifi_return" = opening ] || wifi_return=off ;;
        '') return ;;
        *) wifi_return=off ;;
    esac
}

wifi_last="$(read_value mswifi)"
last="$(read_value msradio)"
# Switched off by this script before a restart.
if [ -f "${WIFI_MARK}" ] ; then
	wireless 1
	rm -f "${WIFI_MARK}"
fi
read -r up rest < "${UPTIME}"
up="${up%%.*}"
# The page gets its first forecast before Wi-Fi may sleep.
fetched="$(read_value msfetched)"
idle_since="" window="${up}" fetched_before="${fetched}" bars=-1 rejoined=0
look_at=0 weather_at=0 wifi_at=0 minute_at=0
alarms="$(read_value msalarm)"
checked="$(date +%H%M)"
report stopped

while true ; do
	# Counts below are in seconds while something plays, connects or Settings opens.
	pause=1
	case "${want},${wifi_return},${net_wait}" in stop,off,0|wait,off,0) pause=2 ;; esac
	sleep "${pause}"
	read -r up rest < "${UPTIME}"
	up="${up%%.*}"
	# Look at the clock when the next minute begins, and every 20 s in case it was set.
	if [ "${up}" -ge "${minute_at}" ] ; then
		second="$(date +%S)"
		second=$((60 - ${second#0}))
		[ "${second}" -le 20 ] || second=20
		minute_at=$((up + second))
		check_alarms
	fi
	check_wifi_return

	if [ -f "${APP_DIR}/index.html" ] ; then
		if [ "${up}" -ge "${wifi_at}" ] ; then
			wifi_at=$((up + 30))
			wifi_status
		fi
		read_page
		if [ -n "$wifi_request" ] && [ "$wifi_request" != "$wifi_last" ]; then
			wifi_last="$wifi_request"
			wake_wifi "settings"
			open_wifi
		fi
		if [ -n "${command}" ] && [ "${command}" != "${last}" ] ; then
			last="${command}"
			handle "${command}"
			continue
		fi
		check_timer
		check_net
		manage_wifi
	elif [ "${want}" = "play" ] || [ "${want}" = "wait" ] ; then
		# Storage is lent to a computer over USB: the radio stops, alarms still ring.
		go_idle
		reported=""
	fi

	if [ "${want}" = "stop" ] || [ "${want}" = "wait" ] ; then
		[ -n "${reported}" ] || [ ! -f "${APP_DIR}/index.html" ] || report stopped
		continue
	fi

	# Keep polling commands and alarms while muted, without retrying the stream.
	[ "${want}" != play ] || [ "${level}" -ne 0 ] || continue
	if [ -n "${pending}" ] ; then
		[ "${net_wait}" -gt 0 ] || start_player
		continue
	fi
	ticks=$((ticks + 1))
	if kill -0 "${player_pid}" 2>/dev/null ; then
		if sounding ; then
			silent=0
			if [ -z "${heard}" ] ; then
				heard=1
				set_speaker "${level}"
				log "speaker=$(cat "${SPEAKER}" 2>&1) headset=$(cat "${HEADSET}" 2>&1)"
			fi
			[ "${ticks}" -lt 20 ] || fails=0
			if [ "${want}" = "ring" ] ; then
				report "${ringing}"
			else
				reconnect=1
				read_title
				report playing
			fi
			case "${ticks}" in 5|15|30) log_memory ;; esac
			[ "$((ticks % 60))" -ne 0 ] || log_memory
			[ "${ticks}" -lt 100 ] || [ "$((ticks % 30))" -ne 0 ] || [ "${want}" != "play" ] || check_page
			continue
		fi
		silent=$((silent + 1))
		# The Rust player may need 12 s to connect and 4 s to fill its buffer.
		[ "${silent}" -ge 20 ] || continue
		log "audio timeout station=${station}"
		stop_player
	fi

	if [ "${want}" = "ring" ] && [ -n "${heard}" ] ; then
		end_ring
		continue
	fi
	# A finite podcast ends normally. Do not restart it like a dropped live stream.
	if [ "${want}" = play ] && [ -n "${heard}" ]; then
		case "${url}" in
			https://jt.ximalaya.com/*.m4a\?*)
				# Never wait on a downloader still blocked after decoder exit.
				if [ -n "${player_pid}" ] && { [ -n "${active:-}" ] || ! kill -0 "${source_pid}" 2>/dev/null ; } &&
				   wait "${player_pid}" && { [ -n "${active:-}" ] || wait "${source_pid}" ; } ; then
					player_pid="" source_pid=""
					go_idle
					report stopped
					continue
				fi ;;
		esac
	fi
	if [ "${want}" = play ] && [ -n "${active:-}" ]; then
		code=0
		[ -z "${player_pid}" ] || wait "${player_pid}" || code=$?
		player_pid=""
		if [ "${code}" = 75 ]; then
			# Memory was running out: stay stopped instead of filling it again.
			log_memory "stopped to save memory: $(tail -n 1 "${GSTLOG}") "
			go_idle
			report stopped
			continue
		elif [ -z "${heard}" ] && [ "${reconnect}" = 0 ]; then
			# No sound at all: this play gets one try with the old player.
			log "radio-stream gave no sound (exit ${code}), trying the shell player: $(tail -n 3 "${GSTLOG}" | tr '\n' ' ')"
			fallback=1
			start_player
			continue
		fi
	fi
	fails=$((fails + 1))
	log "player ended (try ${fails}): $(tail -n 3 "${GSTLOG}" | tr '\n' ' ')"
	# Only reconnect a live stream that actually played. Keep polling for commands.
	if [ "${want}" = play ]; then
		case "${url}" in https://jt.ximalaya.com/*.m4a\?*) reconnect=0 ;; esac
		if [ "${reconnect}" = 0 ] || [ "${fails}" -ge 3 ]; then
			go_idle
			report failed
			continue
		fi
		report retry
		start_player
	elif [ "${fails}" -lt 5 ] ; then
		start_player
	else
		end_ring
	fi
done
