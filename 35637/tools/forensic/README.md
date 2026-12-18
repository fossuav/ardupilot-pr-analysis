# Instrumented Replay for #35637 and #35649

`forensic_replay_print.patch` (against `8346ad8e55`, master with both
PRs; on the SFD 4.7 beta only its context differs) makes Replay print,
for each EKF3 core:

- `XYCS,TimeUS,core,sum,step`: the output's yaw correction sum and this
  step's correction (rad), at every output predictor step;
- `XIMU,ms,core,vN,vE,vD`: the IMU's own velocity, the EKF's nav-frame
  delta velocities summed, at every prediction step;
- `XGPS,ms,core,vN,vE,vD,sAcc,haveVz`: each GPS velocity sample at its
  delay-compensated time;
- `XHGF,TimeUS,core,VTR,ANE,AD,IN,IE,ID,LE,LZ,BI,CH,SK,OB,VO,IM,ms`: at each
  GPS velocity test, the test ratio, the variances bit 8 added, the
  velocity innovations, a shadow lag estimate that runs with the option
  off too, bad IMU data, clip hold, skipped this step, option on, GPS
  observed axes and the axes tested.

It prints rather than logs: in Replay a dynamic log message is dropped
when no message id is free, and Replay fills the table with the source
log's formats. Logging only; the replayed EKF is unchanged (checked
against flights that replay exactly).

Run Replay with `--force-ekf3` and `--parm EK3_OPTIONS=<value>` once as
flown and once with the bit flipped, keeping stdout as
`out/<name>-<flown|flipped>.txt` and the output BIN as `.bin`, the logs in
`logs/<name>.bin`, under `FORENSIC_DIR`. `REPLAY_FLEET_DIR` points at
the log-analyze skill for its BIN parser. Then `a35637.py`,
`a35637_cal.py`, `sacc.py` and `a35649.py <name>...`.

`apply_patch.py` applies the patch to either tree from its root.
`lagfit.py` and `lagmodel.py` fit the receiver's lag from the `XIMU`
and `XGPS` lines (`FORENSIC_LAG_DIR` holds `<name>.txt`).
