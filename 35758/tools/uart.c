// print the intervals between UART log messages of the first port: written by AP_Vehicle::one_Hz_update
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
int main(int c,char**v){int fd=open(v[1],O_RDONLY);struct stat s;if(fd<0||fstat(fd,&s)||!s.st_size)return 1;const uint8_t*d=mmap(0,s.st_size,PROT_READ,MAP_PRIVATE,fd,0);int len[256]={0},id=-1;len[128]=89;size_t i=0,n=s.st_size;uint64_t last=0;int first=-1;
while(i+3<n){if(d[i]!=0xA3||d[i+1]!=0x95||!len[d[i+2]]){i++;continue;}int t=d[i+2];if(i+len[t]>n)break;if(t==128){len[d[i+3]]=d[i+4]<3?0:d[i+4];if(!memcmp(d+i+5,"UART",4)&&!memcmp(d+i+9,"QB",2))id=d[i+3];}
else if(t==id){uint64_t u;memcpy(&u,d+i+3,8);int k=d[i+11];if(first<0)first=k;if(k==first){if(last&&u>last)printf("%.3f\n",(u-last)*1e-6);last=u;}}
i+=len[t];}return 0;}
