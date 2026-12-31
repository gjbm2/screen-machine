#!/usr/bin/env bash
# Run once on the mini-PC:  sudo ~/kiosk-hdr/kiosk-hdr-install.sh   (asks nothing, needs no terminal)
# Puts the HDR kiosk beside the live one: /opt/kiosk-hdr, /etc/default/kiosk-hdr, kiosk-hdr.service and its dead-man.
# It changes no sudo rules, and starts, stops and enables nothing. Safe to run again (the options file is kept). Undo: kiosk-hdr-remove.sh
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
install -m 755 "$HERE"/kiosk-hdr-{start,launch,cleanup,deadman,signal} $P/libexec/kiosk/
install -m 755 "$HERE/kiosk-sound" $P/libexec/kiosk/
install -m 644 "$HERE/sway-kiosk-hdr.conf" $P/etc/kiosk/
# kept if anybody changed it; the first version as it came (25 Dec) is replaced
[[ $(sha256sum 2>/dev/null < /etc/default/kiosk-hdr) == dacc05664ad6* ]] && rm /etc/default/kiosk-hdr
[[ -e /etc/default/kiosk-hdr ]] || install -m 644 "$HERE/kiosk-hdr.default" /etc/default/kiosk-hdr

# 2. the units (not enabled, not started; but for the TVs' sound, which touches no picture)
for u in kiosk-hdr.service kiosk-hdr-deadman.service; do
    sed "s/@@KIOSK_USER@@/$KUSER/" "$HERE/$u" | install -m 644 /dev/stdin /etc/systemd/system/$u
done
# The kiosk itself is the HDR one since 25 Dec 2026. Back to the ordinary one: remove this file, daemon-reload, restart kiosk.service.
install -D -m 644 "$HERE/kiosk-hdr.conf" /etc/systemd/system/kiosk.service.d/hdr.conf
install -m 644 "$HERE/kiosk-sound.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable kiosk-sound.service; systemctl restart kiosk-sound.service

# 3. what the driver tells the TVs on a clean kiosk, to compare with after each visit
if [[ $(systemctl is-active kiosk.service) == active ]]; then $P/libexec/kiosk/kiosk-hdr-signal --keep || true; fi

echo "Installed. Nothing was started; the TVs are untouched."
echo "  Over: sudo systemctl start kiosk-hdr.service"
echo "  Back: sudo systemctl start kiosk.service"
