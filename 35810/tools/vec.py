import re,sys
isr=open(sys.argv[1]).read()
H=dict(re.findall(r'#define (STM32_\w+)_HANDLER\s+Vector([0-9A-F]+)',isr)); N=dict(re.findall(r'#define (STM32_\w+)_NUMBER\s+(\d+)',isr)); bad=0
for k in H:
    irq=(int(H[k],16)-0x40)//4
    if k not in N: print('no number',k,irq); continue
    if irq!=int(N[k]): bad+=1; print('WRONG %s handler is for IRQ %d, number is %s'%(k,irq,N[k]))
print(len(H),'handlers',bad,'wrong')
hdr=open(sys.argv[2]).read(); I={k:int(v) for k,v in re.findall(r'^\s+(\w+)_IRQn\s*=\s*(\d+)',hdr,re.M)}
for k in N:
    n=k[6:]
    if n in I and I[n]!=int(N[k]): print('NUMBER differs from ST',k,N[k],I[n])
