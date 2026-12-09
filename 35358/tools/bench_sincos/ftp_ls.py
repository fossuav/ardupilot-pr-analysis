"""List a directory on the board over MAVFTP: ftp_ls.py PORT DIR"""
import logging, sys, time
from pymavlink import mavutil
from pymavlink.mavftp import MAVFTP
logging.basicConfig(level=logging.ERROR)
m = mavutil.mavlink_connection(sys.argv[1], baud=115200, source_system=255, source_component=190)
h = m.recv_match(type="HEARTBEAT", blocking=True, timeout=10)
m.target_system, m.target_component = h.get_srcSystem(), h.get_srcComponent()
for d in sys.argv[2:]:
    f = MAVFTP(m, m.target_system, m.target_component)
    f.cmd_list([d])
    r = f.process_ftp_reply("ListDirectory", timeout=15)
    print(d, "error", r.error_code, [(e.name, e.size_b) for e in f.list_result])
