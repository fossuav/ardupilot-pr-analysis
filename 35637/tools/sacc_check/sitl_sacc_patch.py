"""SITL: NAV-PVT's speed accuracy in mm/s (it was given cm/s, 10x too small), and, for this test only,
a 0.2 m/s floor on the simulated speed accuracy, as a real receiver reports in a hover."""
def edit(path, old, new):
    s = open(path).read()
    assert s.count(old) == 1, (path, old)
    open(path, 'w').write(s.replace(old, new))
edit('libraries/SITL/SIM_GPS_UBLOX.cpp', "    pvt.s_acc = velned.speed_accuracy;\n",
     "    pvt.s_acc = velned.speed_accuracy * 10;  // cm/s -> mm/s\n")
edit('libraries/SITL/SIM_GPS.cpp', "    d.speed_acc = params.vel_err.get().xy().length();\n",
     "    d.speed_acc = MAX(0.2f, params.vel_err.get().xy().length());  // EXPERIMENT floor\n")
print('sitl patched')
