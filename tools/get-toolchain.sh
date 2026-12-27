#!/usr/bin/env bash
# tools/get-toolchain.sh [DIR]
# Everything ./build.sh needs, into DIR (default $CG100_TOOLCHAIN, else ~/.local/share/cg100-toolchain):
#  1. the prebuilt compiler and fxSDK (Linux x86_64: sh-elf-gcc 16.2), its SHA-256 checked;
#  2. gint-cu, the gint CG100+ is linked with, built from the public source at the commit below.
# Run it again after a git pull: it does only what has changed.
# On macOS there is no prebuilt one: the same compiler, fxSDK and C library are built from source, once (docs/DEVELOPING.md, "macOS").
# Host needs: curl, xz, git, cmake, make, python3 with Pillow, libpng (macOS: also libusb, ncurses). Other systems: docs/DEVELOPING.md.
set -euo pipefail
TAG=toolchain-1
SHA=b0617cbe7f02f896f7d8b0014b5b53818a5fd108aada6886b7bbdc0edcfe4ee6
URL=https://github.com/PointOfPressure/cg100-sdk/releases/download/$TAG/cg100-toolchain-linux-x86_64.tar.xz
GINT=https://github.com/PointOfPressure/gint-cu
GINT_COMMIT=365cb607426dfd6ea05d2eade6e744d938fc6f6d
dest="${1:-${CG100_TOOLCHAIN:-$HOME/.local/share/cg100-toolchain}}"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# macOS: cgdoom-cg100's own build script, at a fixed commit, with the sources its docs/DEVELOPMENT.md names. All in $dest-build, which stays
# if something fails (steps that are done aren't done again) and is deleted at the end.
DOOM_COMMIT=2617d8958a91b1aed33f750dafb59ea52df53c4c
at_commit() {       # URL COMMIT DIR: that commit alone, on a branch called dev (the script checks "dev" out)
    [ "$(git -C "$3" rev-parse -q --verify dev 2>/dev/null)" != "$2" ] || return 0
    rm -rf "$3"; git init -q "$3"; git -C "$3" fetch -q --depth 1 "$1" "$2"; git -C "$3" checkout -q -B dev FETCH_HEAD
}
build_macos() {
    local w=$dest-build p s
    for p in cmake libpng libusb ncurses xz; do
        brew --prefix --installed "$p" >/dev/null 2>&1 || { echo "Missing: brew install cmake libpng libusb ncurses xz" >&2; exit 1; }; done
    python3 -c 'import PIL' 2>/dev/null || { echo "Missing: python3 -m pip install Pillow" >&2; exit 1; }
    mkdir -p "$w" "$dest"; w=$(cd "$w" && pwd -P); dest=$(cd "$dest" && pwd -P)
    at_commit https://github.com/cheparukhin/cgdoom-cg100 $DOOM_COMMIT "$w/doom"
    p=https://git.planet-casio.com
    at_commit $p/Lephenixnoir/fxsdk a6e46eb6df060dc4e6e931521205e516c92b6c7f "$w/doom/ref/fxsdk"
    at_commit $p/Vhex-Kernel-Core/fxlibc a6903066cf4777aa96556a6da9699d4704867185 "$w/doom/ref/fxlibc"
    at_commit $p/Lephenixnoir/OpenLibm 9828d2e3f265a882af6a5bba8ffe6a00c3eeb8d7 "$w/doom/ref/OpenLibm"
    sed "s|^PREFIX=.*|PREFIX='$dest'|" "$w/doom/tools/build-toolchain.sh" > "$w/doom/tools/build-here.sh"
    for s in fxsdk binutils gcc openlibm fxlibc; do
        [ ! -f "$w/$s.done" ] || continue
        rm -rf "$w/doom/toolchain-build/$s"-*            # (a download or an unpacking that was cut off: again)
        echo "$(date +%H:%M) building $s (log: $w/$s.log)"
        bash "$w/doom/tools/build-here.sh" $s > "$w/$s.log" 2>&1 || { tail -30 "$w/$s.log" >&2; exit 1; }
        touch "$w/$s.done"
    done
}
if [ "$(uname -s)" = Darwin ]; then
    export PATH="$tmp/bin:$PATH"; mkdir -p "$tmp/bin"       # (gint-cu's script asks nproc)
    command -v nproc >/dev/null || { printf '#!/bin/sh\nsysctl -n hw.ncpu\n' > "$tmp/bin/nproc"; chmod +x "$tmp/bin/nproc"; }
    if [ ! -f "$dest/built-from-source" ]; then build_macos; echo "$DOOM_COMMIT" > "$dest/built-from-source"; rm -rf "$dest-build"; fi
elif [ ! -x "$dest/bin/fxsdk" ]; then
    [ "$(uname -sm)" = "Linux x86_64" ] || { echo "The prebuilt toolchain is Linux x86_64 only. Build it instead (docs/DEVELOPING.md)." >&2; exit 1; }
    curl -fL --retry 3 -o "$tmp/tc.tar.xz" "$URL"
    echo "$SHA  $tmp/tc.tar.xz" | sha256sum -c --quiet -
    mkdir -p "$dest"
    tar -xJf "$tmp/tc.tar.xz" -C "$dest" --strip-components=1
fi
dest=$(cd "$dest" && pwd -P)
"$dest/bin/sh-elf-gcc" --version | head -1
if [ "$(cat "$dest/gint-cu.commit" 2>/dev/null)" != "$GINT_COMMIT" ]; then
    git init -q "$tmp/gint-cu"
    git -C "$tmp/gint-cu" fetch -q --depth 1 "$GINT" "$GINT_COMMIT"
    git -C "$tmp/gint-cu" checkout -q FETCH_HEAD
    # (gint's own startup tests take minutes; they are run when gint-cu changes)
    CU_NO_TESTS=1 GINT_CU_BUILD=$tmp/build "$tmp/gint-cu/cu-build.sh" "$dest" > "$tmp/log" 2>&1 || { tail -30 "$tmp/log" >&2; exit 1; }
    echo "$GINT_COMMIT" > "$dest/gint-cu.commit"
fi
echo "Toolchain in $dest, gint-cu ${GINT_COMMIT:0:7}"
[ "$dest" = "$(cd "$HOME" && pwd -P)/.local/share/cg100-toolchain" ] || echo "Set CG100_TOOLCHAIN=$dest so build.sh finds it."
