#!/bin/sh
set -eu
case "${1:-run}" in
 run) action=--clean-home;;
 check) action=--check-home;;
 *) exit 2;;
esac
if [ "$(id -u)" = 0 ]; then echo 'Select the home owner in DSM Task Scheduler.' >&2; exit 1; fi
for py in /usr/bin/python3 /var/packages/Python3/target/usr/local/bin/python3 /usr/local/bin/python3; do
 if [ -x "$py" ]; then
  exec "$py" -I -B /var/packages/PhotoSweep/target/backend/gateway.py "$action"
 fi
done
exit 1
