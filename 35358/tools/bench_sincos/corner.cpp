// the corner of the typical range where a notch is narrowest relative to the centre shift: fs 8 kHz, fc 30-40 Hz, Q 10-11.7, 35-40 dB
#include <cmath>
#include <complex>
#include <cstdio>
#include <random>
struct C { float b0,b1,b2,a1,a2; };
C design_l(float,float,float,float); C design_h(float,float,float,float);
static double g(const C&c,double f,double fs){double w=2*M_PI*f/fs;std::complex<double> z1=std::polar(1.0,-w),z2=z1*z1;return 20*log10(std::abs(((double)c.b0+(double)c.b1*z1+(double)c.b2*z2)/(1.0+(double)c.a1*z1+(double)c.a2*z2)));}
int main(){
    std::mt19937_64 rg(99);std::uniform_real_distribution<double>u(0,1);
    for (float fs : {8000.0f, 4000.0f, 1000.0f}) {
    const int N=40000; double worst=0,wfc=0,watt=0,wq=0; int differ=0;
    for(int n=0;n<N;n++){float fc=30+u(rg)*10;float att=35+u(rg)*5,Q=10+u(rg)*1.7,A=powf(10,-att/40.0f);
        C l=design_l(fs,fc,A,Q),h=design_h(fs,fc,A,Q); if(l.b0==h.b0&&l.b1==h.b1&&l.b2==h.b2&&l.a1==h.a1&&l.a2==h.a2) continue; differ++;
        double bw=fc/Q, x=0; for(int i=-4000;i<=4000;i++){double f=fc+bw*0.05*i/4000.0; x=fmax(x,fabs(g(h,f,fs)-g(l,f,fs)));}
        if(x>worst){worst=x;wfc=fc;watt=att;wq=Q;}}
    printf("fs %.0f: %d notches, %d differ; worst %.3f dB (fc %.3f att %.1f Q %.2f)\n",fs,N,differ,worst,wfc,watt,wq);}
}
