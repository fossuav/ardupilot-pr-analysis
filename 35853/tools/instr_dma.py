"""Test only. Run in a checkout of master d3f00198f6 or of 3d4a2fb3cd: counts DShot sends,
sends given up and commands, and prints them in @SYS/dma.txt."""
import re
def ed(f,subs):
    s=open(f).read()
    for a,b in subs: assert s.count(a)==1,(f,a,s.count(a)); s=s.replace(a,b)
    open(f,"w").write(s)
D="libraries/AP_HAL_ChibiOS/"
new="if (group.dma_handle != nullptr) {" in open(D+"RCOutput_serial.cpp").read()
lock="        group.dma_handle->lock();\n" if new else "    group.dma_handle->lock();\n"
s=open(D+"RCOutput.cpp").read()
i=s.index("void RCOutput::dshot_send(pwm_group &group"); h,t=s[:i],s[i:]
t=t.replace(lock,lock+"    ab_cnt[0]++;\n",1)
j=t.index("< group.dshot_pulse_time_us) {\n")+len("< group.dshot_pulse_time_us) {\n"); t=t[:j]+"        ab_cnt[1]++;\n"+t[j:]
h=h.replace("extern const AP_HAL::HAL& hal;","extern const AP_HAL::HAL& hal;\nextern volatile uint32_t ab_cnt[3];",1); assert "ab_cnt[3]" in h
open(D+"RCOutput.cpp","w").write(h+t)
s=open(D+"RCOutput_serial.cpp").read(); assert s.count(lock)==1
s=s.replace(lock,lock+"    ab_cnt[2]++;\n").replace("extern const AP_HAL::HAL& hal;","extern const AP_HAL::HAL& hal;\nextern volatile uint32_t ab_cnt[3];",1); assert "ab_cnt[3]" in s; open(D+"RCOutput_serial.cpp","w").write(s)
ed(D+"shared_dma.cpp",[("void Shared_DMA::dma_info(ExpandingString &str)\n{","volatile uint32_t ab_cnt[3];\nvoid Shared_DMA::dma_info(ExpandingString &str)\n{"),('    str.printf("DMAV1\\n");','    str.printf("DMAV1\\n");\n    str.printf("AB %lu %lu %lu %lu\\n", (unsigned long)AP_HAL::millis(), (unsigned long)ab_cnt[0], (unsigned long)ab_cnt[1], (unsigned long)ab_cnt[2]);')])
