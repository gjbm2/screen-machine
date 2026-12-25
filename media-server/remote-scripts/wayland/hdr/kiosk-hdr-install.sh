#!/usr/bin/env bash
# Run once on the mini-PC:  sudo ~/kiosk-hdr/kiosk-hdr-install.sh   (asks nothing, needs no terminal)
# Puts the HDR kiosk beside the live one: /opt/kiosk-hdr, /etc/default/kiosk-hdr, kiosk-hdr.service and its dead-man,
# and a sudoers file that lets the kiosk user run two exact commands without a password. It starts, stops and enables
# nothing. Safe to run again (the options file is kept). Undo: kiosk-hdr-remove.sh
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
P=/opt/kiosk-hdr
[[ $EUID == 0 ]] || { echo "Run it with sudo."; exit 1; }
[[ -f /etc/systemd/system/kiosk.service ]] || { echo "No kiosk.service on this machine."; exit 1; }
if [[ $(systemctl is-active kiosk-hdr.service || true) =~ ^(active|activating)$ ]]; then
    echo "The HDR kiosk is running. Go back first (sudo systemctl start kiosk.service), then run this again."; exit 1
fi
KUSER=$(systemctl show -p User --value kiosk.service)
[[ $KUSER =~ ^[a-z_][a-z0-9_-]*$ && $KUSER != root ]] || { echo "Can't tell kiosk.service's user."; exit 1; }

# 1. the prefix
(cd "$HERE" && sha256sum -c --quiet kiosk-hdr.tar.zst.sha256)
sum=$(cut -d' ' -f1 "$HERE/kiosk-hdr.tar.zst.sha256")
if [[ $(cat $P/.tarball 2>/dev/null) != "$sum" ]]; then
    rm -rf $P.new; mkdir $P.new
    tar --zstd -xpf "$HERE/kiosk-hdr.tar.zst" -C $P.new --strip-components=1 --numeric-owner
    chown -R root:root $P.new; chmod 4755 $P.new/chrome/chrome-sandbox   # chown clears setuid; Chrome needs it here
    echo "$sum" > $P.new/.tarball
    rm -rf $P.old; [[ -e $P ]] && mv $P $P.old; mv $P.new $P; rm -rf $P.old
fi
install -d -m 755 $P/libexec/kiosk $P/etc/kiosk
install -m 755 "$HERE"/kiosk-hdr-{start,launch,cleanup,deadman} $P/libexec/kiosk/
install -m 644 "$HERE/sway-kiosk-hdr.conf" $P/etc/kiosk/
[[ -e /etc/default/kiosk-hdr ]] || install -m 644 "$HERE/kiosk-hdr.default" /etc/default/kiosk-hdr

# 2. the units (not enabled, not started)
for u in kiosk-hdr.service kiosk-hdr-deadman.service; do
    sed "s/@@KIOSK_USER@@/$KUSER/" "$HERE/$u" | install -m 644 /dev/stdin /etc/systemd/system/$u
done
systemctl daemon-reload

# 3. exactly two commands without a password
t=$(mktemp); trap 'rm -f "$t"' EXIT
echo "$KUSER ALL=(root) NOPASSWD: /usr/bin/systemctl start kiosk-hdr.service, /usr/bin/systemctl start kiosk.service" > "$t"
visudo -cqf "$t"
install -m 440 -o root -g root "$t" /etc/sudoers.d/kiosk-hdr
visudo -cq || { rm -f /etc/sudoers.d/kiosk-hdr; echo "sudoers check failed; that file was taken out again."; exit 1; }

echo "Installed. Nothing was started; the TVs are untouched."
echo "  Over: sudo systemctl start kiosk-hdr.service"
echo "  Back: sudo systemctl start kiosk.service"
