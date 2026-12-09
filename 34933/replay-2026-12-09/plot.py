#!/usr/bin/env python3
"""Figure for #34933: refused fusions and the Z gyro bias, three Replay builds of one log."""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pymavlink import mavutil

R = os.path.dirname(os.path.abspath(__file__))
TEXT, TEXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
BUILDS = [  # label, run, colour (categorical slots 1-3, validated light)
    ("before #33498", "A_pre33498", "#257de0"),
    ("#33498 merged (and #34933's base)", "B_post33498", "#f47230"),
    ("#34933", "D_34933", "#00b894"),
]
FIRST_FLOW_S, CRASH_S, END_S = 11.114, 33.2, 70.0

plt.rcParams.update({"font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.edgecolor": GRID})
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.4, 6.2), sharex=True,
                               gridspec_kw={"height_ratios": [1, 1], "hspace": 0.28})
fig.patch.set_facecolor(SURF)


def refused_series(run):
    t, n, k = [8.0], [0], 0
    with open(os.path.join(R, "run", run, "ff.csv")) as f:
        for r in csv.DictReader(f):
            if r["refused"] == "1":
                k += 1
                t.append(int(r["t_ms"]) * 1e-3)
                n.append(k)
    t.append(END_S)
    n.append(k)
    return t, n


def gz_series(run):
    m = mavutil.mavlink_connection(os.path.join(R, "run", run, "clean.BIN"))
    t, g = [], []
    while True:
        x = m.recv_match(type="XKF1")
        if x is None:
            break
        if x.C == 100 and x.TimeUS * 1e-6 >= 8.0:
            t.append(x.TimeUS * 1e-6)
            g.append(x.GZ)
    return t, g


for name, run, col in BUILDS:
    t, n = refused_series(run)
    ax1.step(t, n, where="post", color=col, lw=2, label=name)
    t, g = gz_series(run)
    ax2.plot(t, g, color=col, lw=2, label=name)

for ax in (ax1, ax2):
    ax.axvspan(CRASH_S, END_S, color="#f2f2f2", zorder=0, lw=0)
    ax.axvline(FIRST_FLOW_S, color=TEXT2, lw=1, ls=(0, (3, 3)))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_xlim(8, END_S)

ax1.set_title("Fusions the EKF refused (cumulative)", loc="left", fontsize=11, color=TEXT)
ax1.set_ylabel("refused updates")
ax1.text(FIRST_FLOW_S + 0.6, 2350, "first flow fusion, in the hand\n(P indefinite from here with #33498)",
         color=TEXT2, fontsize=8.5, va="top")
ax1.text(CRASH_S + 0.8, 120, "crash and after", color=TEXT2, fontsize=8.5)
ax1.text(END_S - 0.5, 2472 + 60, "#33498: 2472 (661 before disarm)", color=TEXT, fontsize=9, ha="right", va="bottom")
ax1.text(END_S - 0.5, 60, "before #33498 and #34933: none", color=TEXT, fontsize=9, ha="right", va="bottom")
ax1.set_ylim(-80, 2800)

ax2.set_title("Z gyro bias estimate (XKF1.GZ), no yaw reference", loc="left", fontsize=11, color=TEXT)
ax2.set_ylabel("deg/s")
ax2.set_xlabel("log time (s)")
ax2.axhline(0, color=GRID, lw=1, zorder=1)
ax2.text(15.0, 1.62, "before #33498: learned from flow", color=TEXT, fontsize=9, va="bottom")
ax2.text(20.5, 0.28, "#34933: 0.11 deg/s at most in flight", color=TEXT, fontsize=9, va="bottom")
ax2.text(20.5, -0.22, "#33498: held at 0, with P indefinite", color=TEXT, fontsize=9, va="top")
ax2.text(CRASH_S + 0.8, 1.2, "crash, tumble, handling:\nnot comparable", color=TEXT2, fontsize=8.5)
ax2.set_ylim(-1.6, 2.0)

h, lab = ax1.get_legend_handles_labels()
fig.legend(h, lab, loc="upper center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.995))
fig.suptitle("")
out = os.path.join(R, "34933_replay.png")
fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=SURF)
print(out)
