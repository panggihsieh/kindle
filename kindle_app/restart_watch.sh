#!/bin/sh
# Restarts the Kindle once after an update: the computer leaves a file named
# "restart" in the app folder, and this sees it when the USB cable is unplugged.
# emergency.sh runs a copy from /tmp so no file stays open on the USB storage.

APP_DIR="${1:-/mnt/us/meishan}"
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

while true ; do
	sleep 30
	# The app folder is not visible while the storage is lent to a computer.
	if [ -f "${APP_DIR}/index.html" ] && [ -f "${FLAG}" ] ; then
		rm -f "${FLAG}"
		sync
		if [ ! -f "${FLAG}" ] ; then
			reboot
			exit 0
		fi
	fi
done
