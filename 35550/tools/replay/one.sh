#!/bin/bash
# one Replay run: $1 build name, $2 log path, $3 output tag
R=${R:-$PWD/run}; B=${B:-$PWD/bins}  # outputs, and one Replay build per directory under bins/
d=$R/$3/$1; rm -rf $d; mkdir -p $d && cd $d && $B/$1/Replay $2 > out.txt 2>&1; echo "$3 $1 exit $? $(tail -n 1 out.txt)"
