#!/bin/bash
# Build Replay at the worktree's HEAD with one hand-made revert applied, for each
# variant of manual_variants.py, and replay a log through each. Leaves the
# worktree as it found it.
#
# usage: ab_manual.sh WORKTREE LOG OUTDIR VARIANT...
set -u
here="$(cd "$(dirname "$0")" && pwd)"
wt=$1; log=$2; out=$3; shift 3
mkdir -p "$out"
cd "$wt" || exit 1
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "worktree not clean"; exit 1
fi
for v in "$@"; do
    echo "=== $v"
    if python3 "$here/manual_variants.py" "$wt" "$v" && ./waf replay > "$out/$v.build.txt" 2>&1; then
        cp build/sitl/tool/Replay "$out/Replay.$v"
        echo "  built, md5 $(md5sum build/sitl/tool/Replay | cut -c1-8)"
    else
        echo "  not built, see $out/$v.build.txt"
    fi
    git checkout HEAD -- libraries > /dev/null 2>&1
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        echo "  worktree not restored, stopping"; git status --short; exit 1
    fi
    if [ -x "$out/Replay.$v" ]; then
        rm -rf "$out/run.$v" && mkdir -p "$out/run.$v"
        (cd "$out/run.$v" && "$out/Replay.$v" "$log" > replay.out 2>&1)
        echo "  replayed: $(ls "$out/run.$v/logs" | head -1)"
    fi
done
./waf replay > /dev/null 2>&1
echo "restored Replay md5 $(md5sum build/sitl/tool/Replay | cut -c1-8)"
