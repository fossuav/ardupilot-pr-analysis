import glob,sys
from pymavlink import mavutil
for d in sys.argv[1:]:
    fs=sorted(glob.glob(d+'/logs/*.BIN'))
    for f in fs:
        m=mavutil.mavlink_connection(f); on=None
        while True:
            x=m.recv_match(type=['PARM','MSG'])
            if x is None: break
            if x.get_type()=='PARM' and x.Name=='SIM_ACC2_RND':
                t=x.TimeUS*1e-6
                if x.Value>0 and on is None: on=(t,x.Value)
                elif x.Value==0 and on: print(d.split('/')[-1],'amplitude',on[1],'for %.2f s'%(t-on[0])); on=None
            elif x.get_type()=='MSG' and 'clipping' in x.Message: print(d.split('/')[-1],'warned %.2f s after clipping began'%(x.TimeUS*1e-6-(on[0] if on else 0)))
