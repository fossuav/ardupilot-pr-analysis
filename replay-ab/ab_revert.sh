#!/bin/bash
# Build Replay at the worktree's HEAD with one commit reverted, for each commit
# given, and replay a log through each. Leaves the worktree as it found it.
#
# usage: ab_revert.sh WORKTREE LOG OUTDIR COMMIT...
set -u
wt=$1; log=$2; out=$3; shift 3
mkdir -p "$out"
cd "$wt" || exit 1
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "worktree not clean"; exit 1
fi
for c in "$@"; do
    echo "=== $c $(git log -1 --format=%s "$c")"
    if ! git revert --no-commit "$c" > "$out/$c.revert.txt" 2>&1; then
        echo "  revert conflicts, skipped"
        git revert --abort > /dev/null 2>&1
        git checkout HEAD -- . > /dev/null 2>&1
        continue
    fi
    if ./waf replay > "$out/$c.build.txt" 2>&1; then
        cp build/sitl/tool/Replay "$out/Replay.$c"
        echo "  built, md5 $(md5sum build/sitl/tool/Replay | cut -c1-8)"
    else
        echo "  build failed, see $out/$c.build.txt"
    fi
    git revert --quit > /dev/null 2>&1
    git checkout HEAD -- . > /dev/null 2>&1
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        echo "  worktree not restored, stopping"; git status --short; exit 1
    fi
    if [ -x "$out/Replay.$c" ]; then
        rm -rf "$out/run.$c" && mkdir -p "$out/run.$c"
        (cd "$out/run.$c" && "$out/Replay.$c" "$log" > replay.out 2>&1)
        echo "  replayed: $(ls "$out/run.$c/logs" | head -1)"
    fi
done
./waf replay > /dev/null 2>&1
echo "restored Replay md5 $(md5sum build/sitl/tool/Replay | cut -c1-8)"
