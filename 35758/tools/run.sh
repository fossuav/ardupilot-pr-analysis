#!/bin/sh
# run.sh NAME BINARY [VAR=VALUE] : run the clipping test in its own folder and network namespace
S=$SCRATCH; D=$S/r/$1; mkdir -p $D/build/sitl/bin $D/logs $D/bl
cp -a /home/andy/github/clip-fix/Tools /home/andy/github/clip-fix/ArduCopter /home/andy/github/clip-fix/.git* $D/ 2>/dev/null; ln -s /home/andy/github/clip-fix/libraries /home/andy/github/clip-fix/modules $D/
cp $S/$2 $D/build/sitl/bin/arducopter; cd $D
env ${3:-X=1} BUILDLOGS=$D/bl unshare -rn sh -c 'ip link set lo up && exec timeout 200 /home/andy/venv-ardupilot/bin/python3 Tools/autotest/autotest.py test.Copter.AccelClippingWarning' > $S/r/$1.log 2>&1
echo "$1 ${3:-}: $(grep -c '>>>> PASSED STEP' $S/r/$1.log) passed; $(grep -oE '[0-9]+ clips from [a-z ]*' $S/r/$1.log | sort -u | tr '\n' ';') $(grep -oE '(Warned (of|after|again)[^)\"]*|Failed to receive text[^)\"]*|Only [0-9]+ clips[^)\"]*|did not[^)]*IMU1[^)]*)' $S/r/$1.log | sort | uniq -c | sort -rn | sed -n 1p)"
