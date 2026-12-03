"""Standalone equivalent primitive workload, not full protocol or application."""
import struct
import time

N=1_000_000
data=tuple(bytes(((i*6+j)*31+7)&255 for j in range(6)) for i in range(4096))

def run():
    checksum=0
    for i in range(N):
        w,h,fps=struct.unpack(">HHH",data[i%4096])
        checksum+=w+h+fps
    return checksum

if __name__=="__main__":
    for r in range(5):
        c=time.thread_time_ns()
        w=time.perf_counter_ns()
        s=run()
        wall=time.perf_counter_ns()-w
        cpu=time.thread_time_ns()-c
        if s!=98685000000:
            raise AssertionError("unexpected checksum")
        if r>=2:
            print(f"drivelink_python,{r},{N},{s},{cpu},{wall}")
