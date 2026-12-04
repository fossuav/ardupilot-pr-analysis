# full parameter backup through the bridge on PORT (wraps the 35513 bench tools)
import os, sys, runpy
BENCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "35513", "tools", "rp2350_bench")
sys.path.insert(0, BENCH)
import mav
mav.PORT = int(sys.argv[1])
sys.argv = ["param_dump.py", sys.argv[2]]
runpy.run_path(os.path.join(BENCH, "param_dump.py"), run_name="__main__")
