// gain difference between helper and libm notches: Codex's two cases, then a dense scan around the centre of random typical notches
#include <cmath>
#include <complex>
#include <cstdio>
#include <random>
struct C { float b0,b1,b2,a1,a2; };
C design_l(float,float,float,float); C design_h(float,float,float,float);
static double g(const C&c,double f,double fs){double w=2*M_PI*f/fs;std::complex<double> z1=std::polar(1.0,-w),z2=z1*z1;return 20*log10(std::abs(((double)c.b0+(double)c.b1*z1+(double)c.b2*z2)/(1.0+(double)c.a1*z1+(double)c.a2*z2)));}
int main(){
    struct K{float fs,fc;double f;} ks[]={{8000,30.6679f,30.6779},{8000,30.0117607f,30.0207386}};
    for(auto k:ks){float A=powf(10,-40/40.0f),Q=11.7f;C l=design_l(k.fs,k.fc,A,Q),h=design_h(k.fs,k.fc,A,Q);printf("fs %.0f fc %.7f at %.7f Hz: libm %.3f dB, helper %.3f dB, diff %.3f\n",k.fs,k.fc,k.f,g(l,k.f,k.fs),g(h,k.f,k.fs),g(h,k.f,k.fs)-g(l,k.f,k.fs));}
    const float rates[]={1000,2000,3201,4000,8000};
    std::mt19937_64 rg(4242);std::uniform_real_distribution<double>u(0,1);
    const int N=200000; double worst=0,wfs=0,wfc=0,watt=0,wq=0,wf=0; int over1=0,over05=0;
    for(int n=0;n<N;n++){float fs=rates[rg()%5];double hi=0.45*fs;float fc=exp(log(30.0)+u(rg)*(log(hi)-log(30.0)));float att=15+u(rg)*25,Q=1+u(rg)*10.7,A=powf(10,-att/40.0f);
        C l=design_l(fs,fc,A,Q),h=design_h(fs,fc,A,Q); if(l.b0==h.b0&&l.b1==h.b1&&l.b2==h.b2&&l.a1==h.a1&&l.a2==h.a2) continue;
        double bw=fc/Q, x=0, xf=0; for(int i=-2000;i<=2000;i++){double f=fc+bw*0.25*i/2000.0; double dd=fabs(g(h,f,fs)-g(l,f,fs)); if(dd>x){x=dd;xf=f;}}
        if(x>1)over1++; if(x>0.5)over05++; if(x>worst){worst=x;wfs=fs;wfc=fc;watt=att;wq=Q;wf=xf;}}
    printf("typical range, %d random notches, dense scan within +-bw/4 of centre: worst %.3f dB (fs %.0f fc %.4f att %.1f Q %.2f at %.5f Hz); over 0.5 dB %d, over 1 dB %d\n",N,worst,wfs,wfc,watt,wq,wf,over05,over1);
}
