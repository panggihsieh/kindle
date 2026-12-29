#!/bin/sh
# Opens the calendar clock after boot. The jailbreak's bridge job runs this file
# as root on framework_ready when it exists at /mnt/us/emergency.sh.
# To undo: delete /mnt/us/emergency.sh over USB and restart.

APP_ID="com.meishan.clock"
APP_DIR="/mnt/us/meishan"
APPREG="/var/local/appreg.db"
COMMAND="/usr/bin/mesquite -l ${APP_ID} -c ${APP_DIR}/"
# 1 keeps the calendar awake while visible, 0 leaves normal sleep enabled.
KEEP_AWAKE=1

trap '' HUP
launch()
{
	echo "boot $(date)"
	if [ ! -f "${APP_DIR}/index.html" ] || [ ! -f "${APP_DIR}/config.xml" ] ; then
		echo "app files missing, leaving the normal home screen"
		return
	fi

	if [ -f "${APP_DIR}/battery.sh" ] ; then
		cp "${APP_DIR}/battery.sh" /tmp/meishan-battery.sh
		/bin/sh /tmp/meishan-battery.sh "${APP_DIR}" > /dev/null 2>&1 &
	fi

	if [ -f "${APP_DIR}/restart_watch.sh" ] ; then
		if cp "${APP_DIR}/restart_watch.sh" /tmp/meishan-restart.sh; then
			for worker in updates power page; do
				/bin/sh /tmp/meishan-restart.sh "$APP_DIR" "$KEEP_AWAKE" "$worker" > /dev/null 2>&1 &
				echo "$worker worker pid=$!"
			done
		fi
	fi

	if [ -f "${APP_DIR}/radio.sh" ] ; then
		cp "${APP_DIR}/radio.sh" /tmp/meishan-radio.sh
		/bin/sh /tmp/meishan-radio.sh "${APP_DIR}" > /dev/null 2>&1 &
	fi

	# Let the normal home screen finish loading first.
	sleep 20

	current="$(sqlite3 "${APPREG}" "SELECT value FROM properties WHERE handlerId='${APP_ID}' AND name='command';")"
	if [ "${current}" != "${COMMAND}" ] ; then
		echo "registering app"
		sqlite3 "${APPREG}" "BEGIN;
DELETE FROM properties WHERE handlerId='${APP_ID}';
DELETE FROM handlerIds WHERE handlerId='${APP_ID}';
INSERT INTO handlerIds VALUES ('${APP_ID}');
INSERT INTO properties (handlerId, name, value) VALUES ('${APP_ID}','command','${COMMAND}');
INSERT INTO properties (handlerId, name, value) VALUES ('${APP_ID}','unloadPolicy','unloadOnPause');
COMMIT;" || { echo "registration failed" ; return ; }
	fi

	lipc-set-prop com.lab126.appmgrd start "app://${APP_ID}"
	echo "start exit code $?"
	sleep 10
	echo "active app: $(lipc-get-prop com.lab126.appmgrd activeApp)"
	echo "battery: system=$(lipc-get-prop com.lab126.powerd battLevel 2>&1) file=$(cat "${APP_DIR}/battery.js" 2>&1)"
}

# Run in the background so boot is never held up.
launch > "${APP_DIR}/boot.log" 2>&1 < /dev/null &
