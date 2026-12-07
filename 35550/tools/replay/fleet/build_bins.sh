#!/bin/bash
# Build Replay for #35550's base and head, double and single precision, in one
# scratch worktree, and copy each binary aside.
#
# usage: build_bins.sh WORKTREE BINDIR
set -u
main=${MAIN:-$PWD}  # an ArduPilot checkout with the submodules initialised
wt=$1; bins=$2
base=e87d40e0f3
head=c7661045c6
mkdir -p "$bins"
if [ ! -d "$wt" ]; then
    git -C "$main" worktree add -q --detach "$wt" "$base" || exit 1
fi
cd "$wt" || exit 1
git config -f .gitmodules --get-regexp 'submodule\..*\.path' | awk '{print $2}' | while read -r p; do
    if [ -e "$main/$p/.git" ]; then
        git submodule update -q --init --reference "$main/$p" "$p" || { echo "submodule $p failed"; exit 1; }
    else
        git submodule update -q --init "$p" || { echo "submodule $p failed"; exit 1; }
    fi
done || exit 1
for prec in double single; do
    opt=""; [ "$prec" = single ] && opt="--ekf-single"
    ./waf configure --board sitl $opt > "$bins/configure-$prec.txt" 2>&1 || { echo "configure $prec failed"; exit 1; }
    for c in $base $head; do
        name=$([ "$c" = "$base" ] && echo master || echo pr)-$prec
        git checkout -q --detach "$c" || exit 1
        if ./waf replay > "$bins/build-$name.txt" 2>&1; then
            mkdir -p "$bins/$name" && cp build/sitl/tool/Replay "$bins/$name/Replay"
            echo "$name $(git log -1 --format=%h) md5 $(md5sum build/sitl/tool/Replay | cut -c1-8)"
        else
            echo "$name build failed, see $bins/build-$name.txt"; exit 1
        fi
    done
done
