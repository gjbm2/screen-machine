#!/bin/bash
# kernel_617.sh: put Ubuntu's 6.17 kernel on the kiosk and start it ONCE. sudo bash kernel_617.sh
# Why: 6.17 can show compressed 10 bit, 6.8 cannot, and Chrome's drawing then costs the graphics chip about a quarter less (README.md).
# Way back: switch the kiosk off and on. The usual start stays the kernel that is running now, until `kernel_617.sh keep`.
set -euo pipefail
[[ $EUID == 0 ]] || { echo "run it with sudo"; exit 1; }
CFG=/boot/grub/grub.cfg
entry() { # the boot menu's own name for a kernel
  local sub id
  sub=$(grep -oE "gnulinux-advanced-[0-9a-f-]+" $CFG | head -1)
  id=$(grep -oE "gnulinux-$1-advanced-[0-9a-f-]+" $CFG | head -1)
  [[ -n $sub && -n $id ]] || { echo "no boot entry for $1: nothing is changed about the start" >&2; return 1; }
  echo "$sub>$id"
}
if [[ ${1:-} == keep ]]; then
  E=$(entry "$(uname -r)"); grub-set-default "$E"; echo "the usual start is $(uname -r) now"; exit 0
fi
OLD=$(uname -r); [[ $OLD == 6.8.* ]] || { echo "already on $OLD"; exit 1; }
apt-get update -q
NEW=$(apt-cache search --names-only '^linux-image-6\.17\.0-[0-9]+-generic$' | awk '{print $1}' | sort -V | tail -1); NEW=${NEW#linux-image-}
[[ -n $NEW ]] || { echo "no 6.17 kernel on offer"; exit 1; }
# No headers: the unused USB Wi-Fi driver would be built against it and may fail.
DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends "linux-image-$NEW" "linux-modules-extra-$NEW"
cp -n /etc/default/grub /etc/default/grub.before-617
sed -i 's/^GRUB_DEFAULT=.*/GRUB_DEFAULT=saved/' /etc/default/grub
update-grub
O=$(entry "$OLD"); N=$(entry "$NEW")
grub-set-default "$O"; grub-reboot "$N"
U=${SUDO_USER:?run it with sudo from the kiosk user}; F=$(getent passwd "$U" | cut -d: -f6)/kiosk-hdr/kiosk-hdr.env
grep -qs KIOSK_HIDE_CCS "$F" || sudo -u "$U" tee -a "$F" >/dev/null <<'L'
# compressed 10 bit, on a kernel that can show it (kernel_617.sh)
[[ $(uname -r) == 6.8.* ]] || KIOSK_HIDE_CCS=0
L
echo "restarting into $NEW, this once"; sleep 3; systemctl reboot
