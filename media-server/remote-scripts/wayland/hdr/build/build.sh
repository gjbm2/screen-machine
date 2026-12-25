#!/usr/bin/env bash
# Builds the HDR kiosk stack (sway 1.12 + wlroots 0.20.3, the libraries they need, Chrome 159) into one relocatable
# prefix and packs it: <workdir>/out/kiosk-hdr.tar.zst. Runs in a throwaway ubuntu:24.04 container (the mini-PC's
# release), 6 jobs, niced. Not for the mini-PC itself.   Usage: build.sh <workdir>
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
IMAGE=ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09   # 24.04
if [[ ${1:-} != --inside ]]; then
    W=$(mkdir -p "${1:?workdir}" && cd "$1" && pwd); mkdir -p "$W/dl" "$W/out"
    while read -r sum url; do
        f=$W/dl/${url##*/}
        [[ -f $f ]] || curl -fsSL -o "$f" "$url"
        echo "$sum  $f" | sha256sum -c --quiet
    done < <(grep -v '^#' "$HERE/sources.txt")
    exec docker run --rm --name kiosk-hdr-build --cpus 6 -v "$HERE":/build:ro -v "$W/dl":/dl:ro -v "$W/out":/out \
        -e OWNER="$(id -u):$(id -g)" "$IMAGE" nice -n 15 bash /build/build.sh --inside
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends build-essential ninja-build pkgconf python3 git ca-certificates curl \
    patchelf zstd xz-utils bison flex scdoc glslang-tools hwdata libffi-dev libexpat1-dev libxml2-dev \
    libvulkan-dev libgbm-dev libegl-dev libgles-dev liblcms2-dev libseat-dev libudev-dev libsystemd-dev \
    libevdev-dev libmtdev-dev libjson-c-dev libpcre2-dev libcairo2-dev libpango1.0-dev libgdk-pixbuf-2.0-dev \
    xkb-data >/dev/null
install -m755 /dl/meson.pyz /usr/local/bin/meson
P=/opt/kiosk-hdr; mkdir -p $P /src; cd /src
export PKG_CONFIG_PATH=$P/lib/pkgconfig:$P/share/pkgconfig PATH=$P/bin:$PATH LD_LIBRARY_PATH=$P/lib
for f in /dl/*.tar.*; do [[ $f == *.sig || $f == *sum || $f == *.sha512 ]] || tar xf "$f"; done
clone() { git -c advice.detachedHead=false clone -q --depth 1 --branch "$2" "$1" "$4"; [[ $(git -C "$4" rev-parse HEAD) == "$3" ]]; }
clone https://github.com/xkbcommon/libxkbcommon.git xkbcommon-1.13.3 0d62b9dd1598fae61c7432501ee038446a4f9cf8 libxkbcommon
clone https://gitlab.freedesktop.org/libinput/libinput.git 1.30.4 7ad8b37ffcc71aceb8eb4d079d22490e87168f49 libinput
for p in sdr-white client-formats; do patch -d wlroots-0.20.3 -p1 < /build/wlroots-$p.patch; done   # wlroots-headless-test.patch: only for trial/headless_bench.py

b() {  # b <dir> [meson options]
    local d=$1; shift
    echo "=== $d"
    meson setup "$d/b" "$d" --prefix=$P --libdir=lib --sysconfdir=$P/etc --buildtype=release "$@" >"/tmp/$d.log" 2>&1 \
        && ninja -j6 -C "$d/b" install >>"/tmp/$d.log" 2>&1 || { tail -60 "/tmp/$d.log"; exit 1; }
}
b wayland-1.26.0 -Dtests=false -Ddocumentation=false -Ddtd_validation=false
b wayland-protocols-1.50 -Dtests=false
b libdrm-2.4.134 -Dauto_features=disabled -Dintel=disabled -Dudev=false -Dtests=false -Dman-pages=disabled -Dcairo-tests=disabled -Dvalgrind=disabled
b pixman-0.46.4 -Dtests=disabled -Ddemos=disabled -Dgtk=disabled -Dlibpng=disabled -Dopenmp=disabled
b libdisplay-info-0.4.0
b libliftoff-0.5.0
b libxkbcommon -Denable-tools=false -Denable-x11=false -Denable-docs=false -Denable-xkbregistry=false \
    -Denable-wayland=false -Dxkb-config-root=/usr/share/X11/xkb -Dx-locale-root=/usr/share/X11/locale
b libinput -Dlibwacom=false -Ddebug-gui=false -Dtests=false -Dlua-plugins=disabled
b wlroots-0.20.3 -Dexamples=false -Dxwayland=disabled -Dxcb-errors=disabled -Dbackends=drm,libinput \
    -Drenderers=gles2,vulkan -Dallocators=gbm,udmabuf -Dsession=enabled -Dcolor-management=enabled -Dlibliftoff=enabled -Dwerror=false
b sway-1.12 -Dwerror=false -Ddefault-wallpaper=false -Dzsh-completions=false -Dbash-completions=false \
    -Dfish-completions=false -Dtray=disabled -Dgdk-pixbuf=disabled -Dswaybar=false -Dswaynag=false -Dman-pages=enabled
b wayland-utils-1.3.0

# Google Chrome, unpacked as it ships (chrome-sandbox stays setuid root)
dpkg -x /dl/google-chrome-stable_*_amd64.deb /tmp/chrome
mv /tmp/chrome/opt/google/chrome $P/chrome
test "$(stat -c %a $P/chrome/chrome-sandbox)" = 4755

# No development files; binaries find their libraries relative to themselves
rm -rf $P/include $P/lib/pkgconfig $P/share/{pkgconfig,wayland-protocols,aclocal,wayland,man/man3,wayland-sessions} $P/lib/*.a $P/bin/wayland-scanner
for f in $P/bin/* $P/lib/*.so* $P/libexec/libinput/*; do
    [[ -L $f || $(head -c4 "$f" | tail -c3) != ELF ]] && continue
    case $f in */bin/*) r='$ORIGIN/../lib';; */libexec/*) r='$ORIGIN/../../lib';; *) r='$ORIGIN';; esac
    patchelf --force-rpath --set-rpath "$r" "$f"; strip --strip-unneeded "$f"
done
unset LD_LIBRARY_PATH
{ echo "built $(date -u +%F) in ubuntu:24.04"; $P/bin/sway --version; echo "wlroots 0.20.3 + wlroots-sdr-white.patch, wlroots-client-formats.patch"
  echo "wayland 1.26.0, wayland-protocols 1.50, libdrm 2.4.134, pixman 0.46.4, libdisplay-info 0.4.0, libliftoff 0.5.0"
  echo "libxkbcommon 1.13.3, libinput 1.30.4, wayland-utils 1.3.0"; echo "Google Chrome 159.0.8154.112"; } | tee $P/VERSIONS
tar -C /opt --owner=0 --group=0 --numeric-owner -I 'zstd -10 -T6' -cf /out/kiosk-hdr.tar.zst kiosk-hdr
chown "$OWNER" /out/kiosk-hdr.tar.zst; ls -l /out; echo BUILD OK
