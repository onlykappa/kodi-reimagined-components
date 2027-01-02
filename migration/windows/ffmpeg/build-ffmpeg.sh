#!/usr/bin/env bash
# For 1.6, NOT USED BY ANY PACKAGE YET (first made 2026-12-31: 22,101,504 bytes): a small ffmpeg.exe for the Windows app, with only the parts the app uses (AirPlay, Play on TV, Google Drive's MP4).
# The one shipped in 1.5 (gyan.dev essentials) is 105 MB. GPL, because of libx264, as the one shipped today; it is run as a separate program, never linked.
# Made on Linux for Windows x64 (Ubuntu 24.04), everything in one file, no DLL beside it. The sources and their checksums are in sources.json, nowhere else.
# Needs: gcc-mingw-w64-x86-64-posix g++-mingw-w64-x86-64-posix nasm meson ninja-build cmake pkg-config autoconf automake libtool git curl python3
# Usage: build-ffmpeg.sh OUT_DIR      -> OUT_DIR/ffmpeg.exe, FFMPEG-CONFIG.txt, LICENCES/, sources/ (every source as it was used: the GPL asks that it can be had)
# THIRD-PARTY-NOTICES.txt beside this script takes the place of the one in migration/windows/licences together with the exe: size and sha256 of that very exe, and where its sources can be had
# (@SOURCES@). The package build stops when the words are about another exe.
# Before an exe made here is used anywhere: scripts/windows_ffmpeg_compare.py, old against new.
set -euo pipefail
OUT="$(mkdir -p "${1:?output directory}" && cd "$1" && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${FFMPEG_WORK:-$(mktemp -d "${TMPDIR:-/tmp}/kodi-windows-ffmpeg.XXXXXX")}"
PRE="$WORK/prefix"; SRC="$WORK/src"; T=x86_64-w64-mingw32
mkdir -p "$PRE/lib/pkgconfig" "$PRE/include" "$SRC" "$OUT/LICENCES" "$OUT/sources"
export PKG_CONFIG_LIBDIR="$PRE/lib/pkgconfig" PKG_CONFIG_PATH=
export CC="$T-gcc-posix" CXX="$T-g++-posix" AR="$T-ar" RANLIB="$T-ranlib" STRIP="$T-strip"
JOBS="$(nproc)"

lock() { python3 - "$HERE/sources.json" "$1" "$2" <<'PY'
import json, sys
row = next(x for x in json.load(open(sys.argv[1], encoding='utf-8'))['sources'] if x['id'] == sys.argv[2])
print(row.get(sys.argv[3], ''))
PY
}

get() {      # get ID: the source, checked, in $SRC/ID
  local id="$1" dir="$SRC/$1" url git commit only
  [[ -e "$dir/.checked" ]] && return
  rm -rf "$dir"; mkdir -p "$dir"
  url="$(lock "$id" url)"; git="$(lock "$id" git)"
  if [[ -n "$url" ]]; then
    local file="$OUT/sources/${url##*/}"
    curl --fail --location --proto '=https' --retry 3 --max-time 300 -o "$file" "$url"
    echo "$(lock "$id" sha256)  $file" | sha256sum -c -
    tar -xf "$file" --strip-components=1 -C "$dir"
  else
    commit="$(lock "$id" commit)"; only="$(lock "$id" only)"
    git -C "$dir" init -q; git -C "$dir" remote add origin "$git"
    if [[ -n "$only" ]]; then
      git -C "$dir" sparse-checkout set "$only"
      git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$commit"
    else
      git -C "$dir" fetch -q --depth 1 origin "$commit"
    fi
    git -C "$dir" -c advice.detachedHead=false checkout -q FETCH_HEAD
    [[ "$(git -C "$dir" rev-parse HEAD)" == "$commit" ]] || { echo "$id: not the pinned commit" >&2; exit 1; }
    if [[ "$(lock "$id" submodules)" == True ]]; then git -C "$dir" submodule update -q --init --recursive --depth 1; fi      # the commit names theirs
    tar --exclude=.git -cJf "$OUT/sources/$id-$(lock "$id" version).tar.xz" -C "$SRC" "$id"
  fi
  local found=0 text
  for text in COPYING COPYING.GPLv2 LICENSE LICENSE.txt LICENSE.TXT LICENSE.md README docs/FTL.TXT; do
    if [[ -f "$dir/$text" ]]; then cp "$dir/$text" "$OUT/LICENCES/$id-$(basename "$text")"; found=1; fi
  done
  [[ $found == 1 ]] || echo "$id: no licence text found, add it by hand"
  touch "$dir/.checked"
}

cat > "$WORK/cross.ini" <<INI
[binaries]
c = '$CC'
cpp = '$CXX'
ar = '$AR'
strip = '$STRIP'
windres = '$T-windres'
pkg-config = 'pkg-config'
[built-in options]
c_link_args = ['-static']
cpp_link_args = ['-static']
[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
INI
meson_lib() {      # meson_lib ID OPTIONS...
  local id="$1"; shift
  get "$id"
  meson setup "$WORK/build-$id" "$SRC/$id" --cross-file "$WORK/cross.ini" --prefix "$PRE" --libdir lib --buildtype release --default-library static --wrap-mode nodownload "$@"
  ninja -C "$WORK/build-$id" install
}

# --- the libraries
get zlib
make -C "$SRC/zlib" -f win32/Makefile.gcc PREFIX="$T-" CC="$CC" -j"$JOBS" libz.a
cp "$SRC/zlib/libz.a" "$PRE/lib/"; cp "$SRC/zlib/zlib.h" "$SRC/zlib/zconf.h" "$PRE/include/"

get x264
(cd "$SRC/x264" && ./configure --host="$T" --cross-prefix="$T-" --prefix="$PRE" --enable-static --disable-cli --disable-opencl --bit-depth=8 && make -j"$JOBS" && make install)

meson_lib dav1d -Denable_tools=false -Denable_tests=false
meson_lib freetype -Dharfbuzz=disabled -Dbrotli=disabled -Dpng=disabled -Dbzip2=disabled -Dzlib=internal
meson_lib fribidi -Ddocs=false -Dtests=false -Dbin=false
meson_lib harfbuzz -Dfreetype=enabled -Dglib=disabled -Dgobject=disabled -Dcairo=disabled -Dicu=disabled -Dtests=disabled -Ddocs=disabled -Dutilities=disabled

get libass      # finds the fonts of Windows itself (DirectWrite), as today's does
(cd "$SRC/libass" && ./configure --host="$T" --prefix="$PRE" --enable-static --disable-shared --disable-fontconfig --disable-libunibreak && make -j"$JOBS" && make install)

get zimg
(cd "$SRC/zimg" && ./autogen.sh && ./configure --host="$T" --prefix="$PRE" --enable-static --disable-shared && make -j"$JOBS" && make install)

# --- the graphics cards: headers, and Intel's small loader; the real parts come with each card's driver
get nv-codec-headers; make -C "$SRC/nv-codec-headers" PREFIX="$PRE" install
get amf-headers; mkdir -p "$PRE/include/AMF"; cp -r "$SRC/amf-headers/amf/public/include/." "$PRE/include/AMF/"
get libvpl
cmake -S "$SRC/libvpl" -B "$WORK/build-libvpl" -G Ninja -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=AMD64 -DCMAKE_C_COMPILER="$CC" -DCMAKE_CXX_COMPILER="$CXX" -DCMAKE_RC_COMPILER="$T-windres" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PRE" -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DBUILD_EXAMPLES=OFF -DINSTALL_EXAMPLES=OFF
ninja -C "$WORK/build-libvpl" install

# --- ffmpeg, only what the app asks for. A part missing here shows with one kind of film only: change the list together with scripts/test_windows_ffmpeg_build.py
VIDEO_IN=(h264 hevc av1 libdav1d vp9 vp8 mpeg1video mpeg2video mpeg4 msmpeg4v1 msmpeg4v2 msmpeg4v3 wmv1 wmv2 wmv3 vc1 h263 flv theora mjpeg hevc_qsv rawvideo wrapped_avframe)
AUDIO_IN=(aac aac_latm ac3 eac3 dca truehd mlp flac opus vorbis mp3float mp2float mp1float alac wmav1 wmav2 wmapro wmalossless wavpack
          pcm_s16le pcm_s16be pcm_s24le pcm_s24be pcm_s32le pcm_s32be pcm_f32le pcm_f64le pcm_u8 pcm_bluray pcm_dvd adpcm_ms adpcm_ima_wav)
TEXT_IN=(subrip srt ass ssa movtext webvtt text pgssub dvdsub dvbsub xsub)      # the last four are pictures: known, so that ffmpeg says "text to text" and not "unknown"
MADE=(libx264 h264_nvenc h264_qsv h264_amf aac movtext subrip srt pcm_s16le wrapped_avframe)
FILES_IN=(matroska mov mpegts mpegps mpegvideo h264 hevc avi asf flv ogg rm hls aac ac3 eac3 mp3 wav srt ass webvtt)
FILES_OUT=(mp4 mov hls mpegts srt framecrc null)
FILTERS=(scale format null trim setpts fps zscale tonemap subtitles vpp_qsv hwdownload hwupload testsrc testsrc2 sine aresample aformat anull atrim asetpts transpose rotate hflip vflip crop)
HELPERS=(h264_mp4toannexb hevc_mp4toannexb aac_adtstoasc extract_extradata vp9_superframe vp9_superframe_split av1_frame_merge av1_frame_split null setts)
PARSERS=(h264 hevc av1 vp9 vp8 mpegvideo mpeg4video vc1 h263 mjpeg aac aac_latm ac3 dca mlp flac opus vorbis mpegaudio dvdsub dvbsub)
PROTOCOLS=(file pipe http https httpproxy tcp tls crypto data)
CARD_READS=(av1_d3d11va av1_d3d11va2)
FLAGS=(--enable-gpl --enable-version3 --disable-everything --disable-autodetect --disable-doc --disable-debug --disable-ffplay --disable-ffprobe --disable-shared --enable-static --disable-w32threads --enable-pthreads
  --enable-zlib --enable-schannel --enable-libx264 --enable-libdav1d --enable-libass --enable-libfreetype --enable-libfribidi --enable-libharfbuzz --enable-libzimg
  --enable-ffnvcodec --enable-nvenc --enable-amf --enable-libvpl --enable-d3d11va --enable-dxva2 --enable-indev=lavfi)
add() { local kind="$1" name; shift; for name in "$@"; do FLAGS+=("--enable-$kind=$name"); done; }
add decoder "${VIDEO_IN[@]}" "${AUDIO_IN[@]}" "${TEXT_IN[@]}"
add encoder "${MADE[@]}"
add demuxer "${FILES_IN[@]}"
add muxer "${FILES_OUT[@]}"
add filter "${FILTERS[@]}"
add bsf "${HELPERS[@]}"
add parser "${PARSERS[@]}"
add protocol "${PROTOCOLS[@]}"
add hwaccel "${CARD_READS[@]}"

get ffmpeg
mkdir -p "$WORK/build-ffmpeg"; cd "$WORK/build-ffmpeg"
"$SRC/ffmpeg/configure" --prefix="$WORK/installed" --enable-cross-compile --target-os=mingw32 --arch=x86_64 --cross-prefix="$T-" --cc="$CC" --cxx="$CXX" --pkg-config=pkg-config --pkg-config-flags=--static \
  --extra-cflags="-I$PRE/include" --extra-ldflags="-L$PRE/lib -static" --extra-libs="-lstdc++" --extra-version=kodi-reimagined "${FLAGS[@]}" || { tail -60 ffbuild/config.log >&2; exit 1; }
# configure leaves out, without an error, what it cannot make: each part asked for must be there
missing=0
for flag in "${FLAGS[@]}"; do
  case "$flag" in --enable-*=*)
    kind="${flag#--enable-}"; name="${kind#*=}"; kind="${kind%%=*}"
    want="CONFIG_$(printf '%s_%s' "$name" "$kind" | tr '[:lower:]' '[:upper:]')"
    grep -qE "^#?define $want 1$|^$want=yes$" config_components.h ffbuild/config.mak 2>/dev/null || { echo "not in this build: $kind $name" >&2; missing=1; };;
  esac
done
[[ $missing == 0 ]] || exit 1
make -j"$JOBS" ffmpeg.exe
"$STRIP" -o "$OUT/ffmpeg.exe" ffmpeg.exe
others="$("$T-objdump" -p "$OUT/ffmpeg.exe" | sed -n 's/.*DLL Name: //p' | grep -iE '^lib|stdc|winpthread|vpl' || true)"
[[ -z "$others" ]] || { echo "needs a DLL that Windows does not have: $others" >&2; exit 1; }

{
  echo "ffmpeg.exe for Kodi Reimagined (Windows), a separate program under the GNU GPL, version 3 or later."
  echo "The sources it was made from are the archives beside it (sources/)."
  python3 - "$HERE/sources.json" <<'PY'
import json, sys
for row in json.load(open(sys.argv[1], encoding='utf-8'))['sources']:
    print('%s %s, %s, %s %s' % (row['id'], row['version'], row['licence'], row.get('url') or row['git'], row.get('sha256') or row['commit']))
PY
  echo "configure ${FLAGS[*]}"
} > "$OUT/FFMPEG-CONFIG.txt"
sha256sum "$OUT/ffmpeg.exe"
echo "ffmpeg.exe: $(stat -c %s "$OUT/ffmpeg.exe") bytes (the one of 1.5: 105423872)"
