# read words of the app image from XIP flash through OpenOCD (cores keep running) and compare with two apj images
import json, zlib, base64, socket, sys, time
SEP = b"\x1a"
s = socket.create_connection(("127.0.0.1", 50001), timeout=10)
def tcl(cmd):
    s.sendall(cmd.encode() + SEP)
    buf = b""
    while not buf.endswith(SEP):
        buf += s.recv(65536)
    return buf[:-1].decode(errors="replace").strip()
print("cm0", tcl("rp2350.cm0 curstate"), "cm1", tcl("rp2350.cm1 curstate"))
base = 0x10020000
imgs = {f: zlib.decompress(base64.b64decode(json.load(open(f))['image'])) for f in sys.argv[1:]}
for off in (0x8, 0x50, 0x1000, 0x40000, 0x100000):
    words = tcl("rp2350.cm0 read_memory 0x%x 32 4" % (base + off)).split()
    got = b"".join(int(w, 16).to_bytes(4, "little") for w in words)
    print(hex(off), got.hex(), " ".join("%s=%s" % (f.split('/')[-4], img[off:off+16] == got) for f, img in imgs.items()))
