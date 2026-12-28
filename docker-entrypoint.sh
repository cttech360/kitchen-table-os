#!/bin/sh
# Start as root only to hand the folders to the right user, then go on as that user.
set -e
uid="${PUID:-1000}" gid="${PGID:-1000}"
mkdir -p /vault /data
# A folder that Docker has just made belongs to root. Only an empty one is handed over; your existing files are left alone.
[ -z "$(ls -A /vault)" ] && chown "$uid:$gid" /vault 2>/dev/null || true
[ "$(stat -c %u /data)" = "$uid" ] || chown -R "$uid:$gid" /data
if ! setpriv --reuid "$uid" --regid "$gid" --clear-groups test -w /vault; then
  echo "Kitchen Table can not write in your notes folder. On Linux, set PUID and PGID in .env to the numbers that 'id -u' and 'id -g' show." >&2
  exit 1
fi
exec setpriv --reuid "$uid" --regid "$gid" --clear-groups --no-new-privs "$@"
