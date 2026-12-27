#!/usr/bin/env bash
# Takes the HDR kiosk off the mini-PC again:  sudo ~/kiosk-hdr/kiosk-hdr-remove.sh
# If it is on the TVs, the ordinary kiosk is started first. ~/kiosk-hdr (the download) stays.
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run it with sudo."; exit 1; }
if [[ $(systemctl is-active kiosk-hdr.service || true) =~ ^(active|activating|deactivating)$ ]]; then
    systemctl start kiosk.service
fi
systemctl stop kiosk-hdr-deadman.service 2>/dev/null || true
systemctl disable --now kiosk-sound.service 2>/dev/null || true
rm -f /etc/sudoers.d/kiosk-hdr /etc/systemd/system/kiosk-hdr.service /etc/systemd/system/kiosk-hdr-deadman.service \
      /etc/systemd/system/kiosk-sound.service /etc/default/kiosk-hdr /tmp/kiosk-hdr.pid
systemctl daemon-reload
systemctl reset-failed kiosk-hdr.service kiosk-hdr-deadman.service 2>/dev/null || true
rm -rf /opt/kiosk-hdr /opt/kiosk-hdr.new /opt/kiosk-hdr.old /tmp/chrome-hdr-north /tmp/chrome-hdr-south
visudo -cq
echo "Removed. kiosk.service: $(systemctl is-active kiosk.service || true)"
