// print INS_GYRO_RATE from the first PARM messages of a log
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
int main(int c,char**v){int fd=open(v[1],O_RDONLY);struct stat s;if(fd<0||fstat(fd,&s)||!s.st_size)return 1;const uint8_t*d=mmap(0,s.st_size,PROT_READ,MAP_PRIVATE,fd,0);int len[256]={0},id=-1;len[128]=89;size_t i=0,n=s.st_size;float r=-1;
while(i+3<n){if(d[i]!=0xA3||d[i+1]!=0x95||!len[d[i+2]]){i++;continue;}int t=d[i+2];if(i+len[t]>n)break;if(t==128){len[d[i+3]]=d[i+4]<3?0:d[i+4];if(!memcmp(d+i+5,"PARM",4))id=d[i+3];}
else if(t==id&&!strncmp((const char*)d+i+11,"INS_GYRO_RATE",16)){memcpy(&r,d+i+27,4);break;}
i+=len[t];}printf("%g\n",r);return 0;}
