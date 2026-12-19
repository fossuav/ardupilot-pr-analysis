// print VIBE clip counters, EV, ERR, ARM, MSG and a few PARMs from a DataFlash log
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
typedef struct { int len; char name[5]; char fmt[17]; char lab[65]; } F;
static F f[256];
static int sz(char c){switch(c){case 'b':case 'B':case 'M':return 1;case 'h':case 'H':case 'c':case 'C':case 'g':return 2;case 'i':case 'I':case 'f':case 'n':case 'e':case 'E':case 'L':return 4;case 'd':case 'q':case 'Q':return 8;case 'N':return 16;case 'Z':case 'a':return 64;}return 0;}
static int off(F *m,const char *n,char *t){int o=3,i=0;char l[65];strcpy(l,m->lab);for(char *p=strtok(l,",");p;p=strtok(NULL,","),i++){if(!strcmp(p,n)){*t=m->fmt[i];return o;}o+=sz(m->fmt[i]);}return -1;}
static double get(const uint8_t *p,F *m,const char *n){char t;int o=off(m,n,&t);if(o<0)return -1;p+=o;switch(t){case 'B':case 'M':return *p;case 'b':return (int8_t)*p;case 'H':{uint16_t v;memcpy(&v,p,2);return v;}case 'c':case 'h':{int16_t v;memcpy(&v,p,2);return v;}case 'I':{uint32_t v;memcpy(&v,p,4);return v;}case 'i':{int32_t v;memcpy(&v,p,4);return v;}case 'f':{float v;memcpy(&v,p,4);return v;}case 'Q':{uint64_t v;memcpy(&v,p,8);return v;}}return -1;}
int main(int c,char **v){int fd=open(v[1],O_RDONLY);struct stat s;if(fd<0||fstat(fd,&s)||!s.st_size)return 1;const uint8_t *d=mmap(0,s.st_size,PROT_READ,MAP_PRIVATE,fd,0);madvise((void*)d,s.st_size,MADV_SEQUENTIAL);
 size_t i=0,n=s.st_size;f[128].len=89;strcpy(f[128].name,"FMT");double last=0;
 while(i+3<n){if(d[i]!=0xA3||d[i+1]!=0x95||!f[d[i+2]].len){i++;continue;}F *m=&f[d[i+2]];if(i+m->len>n)break;const uint8_t *p=d+i;
  if(d[i+2]==128){F *q=&f[p[3]];q->len=p[4];memcpy(q->name,p+5,4);memcpy(q->fmt,p+9,16);memcpy(q->lab,p+25,64);if(q->len<3)q->len=0;}
  else if(!strcmp(m->name,"VIBE")){double t=get(p,m,"TimeUS")*1e-6;last=t;char x;
    if(off(m,"Clip",&x)>=0)printf("V %.3f %g %.0f %.1f %.1f %.1f\n",t,get(p,m,off(m,"IMU",&x)>=0?"IMU":"I"),get(p,m,"Clip"),get(p,m,"VibeX"),get(p,m,"VibeY"),get(p,m,"VibeZ"));
    else for(int k=0;k<3;k++){char nm[8];sprintf(nm,"Clip%d",k);if(off(m,nm,&x)>=0)printf("V %.3f %d %.0f %.1f %.1f %.1f\n",t,k,get(p,m,nm),k?0:get(p,m,"VibeX"),k?0:get(p,m,"VibeY"),k?0:get(p,m,"VibeZ"));}}
  else if(!strcmp(m->name,"XKF3")){char x;if(off(m,"IVD",&x)>=0)printf("3 %.3f %g %.3f %.3f\n",get(p,m,"TimeUS")*1e-6,get(p,m,"C"),get(p,m,"IVD")*0.01*(x==(char)99?1:1),get(p,m,"IPD")*0.01);}
  else if(!strcmp(m->name,"XKF4")){printf("4 %.3f %g %g %g %g\n",get(p,m,"TimeUS")*1e-6,get(p,m,"C"),get(p,m,"SV")*0.01,get(p,m,"SH")*0.01,get(p,m,"PI"));}
  else if(!strcmp(m->name,"XKF2")){printf("2 %.3f %g %.4f\n",get(p,m,"TimeUS")*1e-6,get(p,m,"C"),get(p,m,"AZ")*0.01);}
  else if(!strcmp(m->name,"IMU")){static int ni;char x;if(ni++%200<3&&off(m,"AHz",&x)>=0)printf("H %g %g\n",get(p,m,"I"),get(p,m,"AHz"));}
  else if(!strcmp(m->name,"EV"))printf("E %.3f %g\n",get(p,m,"TimeUS")*1e-6,get(p,m,"Id"));
  else if(!strcmp(m->name,"ERR"))printf("R %.3f %g %g\n",get(p,m,"TimeUS")*1e-6,get(p,m,"Subsys"),get(p,m,"ECode"));
  else if(!strcmp(m->name,"ARM"))printf("A %.3f %g\n",get(p,m,"TimeUS")*1e-6,get(p,m,"ArmState"));
  else if(!strcmp(m->name,"STAT"))printf("S %.3f %g %g\n",get(p,m,"TimeUS")*1e-6,get(p,m,"isFlying"),get(p,m,"Armed"));
  else if(!strcmp(m->name,"MSG")){char b[65]={0};char t;int o=off(m,"Message",&t);if(o>0){memcpy(b,p+o,64);for(char *q=b;*q;q++)if(*q<32||*q>126)*q='?';printf("M %.3f %s\n",get(p,m,"TimeUS")*1e-6,b);}}
  else if(!strcmp(m->name,"PARM")){char b[17]={0},t;int o=off(m,"Name",&t);if(o>0){memcpy(b,p+o,16);if(!strncmp(b,"INS_ACC",7)&&strstr(b,"ID")||!strcmp(b,"FRAME_CLASS")||!strcmp(b,"FS_VIBE_ENABLE")||!strcmp(b,"INS_FAST_SAMPLE")||!strncmp(b,"INS_USE",7))printf("P %s %.0f\n",b,get(p,m,"Value"));}}
  i+=m->len;}
 printf("Z %.3f\n",last);return 0;}
