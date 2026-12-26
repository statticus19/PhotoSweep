#!/bin/sh
set -eu
out=$PWD
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
mkdir -p ui/images scripts conf
if [ -z "${CITY_ARCHIVE:-}" ]; then python3 -m pip download --no-deps --no-binary=:all: reverse_geocoder==1.5.1 -d .; CITY_ARCHIVE=$PWD/reverse_geocoder-1.5.1.tar.gz; fi
python3 "$out/cities.py" "$CITY_ARCHIVE"
chmod 644 ui/cities.json
python3 "$out/places.py"
chmod 755 ui/places
chmod 644 ui/places/*.json
cat > INFO <<'END'
package="PhotoSweep"
displayname="PhotoSweep"
version="0.5.10-0025"
arch="x86_64"
os_min_ver="7.4.1-90080"
maintainer="statticus19"
description="Button-based review with a 30-day queue and automatic deletion."
dsmuidir="ui"
dsmappname="com.statticus19.PhotoSweep"
startable="yes"
END
echo '{"defaults":{"run-as":"package"}}' > conf/privilege
echo '{".url":{"com.statticus19.PhotoSweep":{"type":"url","icon":"images/app_{0}.png","title":"PhotoSweep","desc":"Photo review","url":"/webman/3rdparty/PhotoSweep/index.html","allUsers":true}}}' > ui/config
base64 -d "$out/v3/blackbird.b64" > ui/images/blackbird.png
for i in 16 24 32 48 64 72 120 256; do
 convert ui/images/blackbird.png -resize "${i}x$i" "ui/images/app_$i.png"
done
cp ui/images/app_72.png PACKAGE_ICON.PNG
cp ui/images/app_256.png PACKAGE_ICON_256.PNG
for script in preinst postinst preuninst postuninst preupgrade postupgrade; do
 printf '#!/bin/sh\nexit 0\n' > scripts/$script
done
cat > scripts/start-stop-status <<'END'
#!/bin/sh
test -n "$SYNOPKG_PKGVAR" || exit 1
case "$1" in
start)
 umask 077
 touch "$SYNOPKG_PKGVAR/enabled" || exit 1
 for py in /usr/bin/python3 /var/packages/Python3/target/usr/local/bin/python3 /usr/local/bin/python3; do
   if test -x "$py"; then
     "$py" -I -B /var/packages/PhotoSweep/target/backend/gateway.py --worker </dev/null >"$SYNOPKG_PKGVAR/scanner.log" 2>&1 &
     echo $! >"$SYNOPKG_PKGVAR/scanner.pid"
     break
   fi
 done;;
stop)
 rm -f "$SYNOPKG_PKGVAR/enabled"
 pid=$(cat "$SYNOPKG_PKGVAR/scanner.pid" 2>/dev/null)
 case "$pid" in ''|*[!0-9]*) exit 0;; esac
 if test -r "/proc/$pid/cmdline" && tr '\000' ' ' <"/proc/$pid/cmdline" | grep -Fq ' /var/packages/PhotoSweep/target/backend/gateway.py --worker '; then
   kill "$pid" || :
 fi
 rm -f "$SYNOPKG_PKGVAR/scanner.pid";;
status) test -f "$SYNOPKG_PKGVAR/enabled" || exit 3;;
*) exit 1;;
esac
END
mkdir backend
cp "$out/cleanup.sh" backend/cleanup.sh
chmod 755 backend/cleanup.sh
cp "$out/v3/index.html" ui/index.html
cp "$out/library.cgi" backend/gateway.py
gcc -static -O2 -Wall -Werror -s -o ui/library.cgi "$out/gateway.c"
chmod 755 scripts/* ui ui/images ui/library.cgi backend
chmod 644 ui/index.html ui/config ui/images/* backend/gateway.py
tar -czf package.tgz ui backend
tar -cf "$out/PhotoSweep-0.5.10.spk" INFO conf scripts package.tgz PACKAGE_ICON*.PNG
