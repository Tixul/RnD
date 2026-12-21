typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#include "data.h"
#include "font.h"
extern const u8 __far prep[],prep_end[],pair[],pair_end[],work[],work_end[];
extern const u8 __far motion[],motion_end[];
extern const u8 __far fused0[],fused0_end[],fused1[],fused1_end[],fused2[],fused2_end[],fused3[],fused3_end[];
extern const u8 __far pub0[],pub0_end[],pub1[],pub1_end[],pub2[],pub2_end[],pub3[],pub3_end[];
static volatile u16 frames,engine,pipeline;
static u16 installed,previous;
static const u8 __far *bases[4],*groups[4],*xy[4];
static const u16 __far *attrs[4];
static void __interrupt vblank(void);
static void text(u16 row,const char __far *s);
static void num(u16 row,u16 n);
static void copy(u32 dst,const u8 __far *src,u16 n);

void main(void)
{
    u16 i,seen,keys;
    frames=0;engine=0;pipeline=0;installed=65535;previous=0;
    bases[0]=bases0;bases[1]=bases1;bases[2]=bases2;bases[3]=bases3;
    groups[0]=groups0;groups[1]=groups1;groups[2]=groups2;groups[3]=groups3;
    xy[0]=xy0;xy[1]=xy1;xy[2]=xy2;xy[3]=xy3;
    attrs[0]=attrs0;attrs[1]=attrs1;attrs[2]=attrs2;attrs[3]=attrs3;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<64;++i){R16(0x5500+i*2)=0;R8(0x56C0+i)=(i*19)&255;R8(0x5680+i)=0;}
    copy(0x5800,pub0,(u16)(pub0_end-pub0));copy(0x5B00,pub1,(u16)(pub1_end-pub1));
    copy(0x5E00,pub2,(u16)(pub2_end-pub2));copy(0x6100,pub3,(u16)(pub3_end-pub3));
    copy(0x6400,prep,(u16)(prep_end-prep));copy(0x6500,pair,(u16)(pair_end-pair));
    copy(0x6700,motion,(u16)(motion_end-motion));R32(0x5558)=(u32)SINE;
    copy(0x4300,fused0,(u16)(fused0_end-fused0));copy(0x4800,fused1,(u16)(fused1_end-fused1));
    copy(0x4D00,fused2,(u16)(fused2_end-fused2));copy(0x5200,fused3,(u16)(fused3_end-fused3));
    copy(0x6600,work,(u16)(work_end-work));R16(0x57FE)=0xA55A;R16(0x66FE)=0x5AA5;
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<8;++i){R16(0xA000+i*2)=0;R16(0xA010+i*2)=GLYPH[i];}
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8202)=0xFFF;R16(0x8282)=0xFFF;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);R32(0x6FCC)=(u32)vblank;R8(0x8000)=0xC0;
    __asm("ldb rb3,0");__asm("ldb rc3,2");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,0");__asm("ldb rc3,3");__asm("ldb rw3,4");__asm("swi 1");
    text(0,"AXS");text(3,"POS");text(6,"WRK");text(9,"ERR");text(12,"A=+");text(15,"OPT");
    __asm(" db 0x06,0x00");seen=frames;
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;keys=R8(0x6F82);
            if((keys&0x10)&&!(previous&0x10))engine=(engine+1)&3;
            if((keys&0x40)&&!(previous&0x40))pipeline^=1;
            previous=keys;
        }
        ((void (*)(void))0x6600)();++R32(0x5540);
    }
}
static void __interrupt vblank(void)
{
    u16 i,m=engine;
    R8(0x6F)=0x4E;R32(0x5510)=R32(0x5540);R32(0x5540)=0;
    R16(0x5518)=R8(0x8009);
    if(installed!=m){
        for(i=0;i<64;++i){R16(0x8800+i*4)=attrs[m][i];R8(0x8802+i*4)=xy[m][i*2];R8(0x8803+i*4)=xy[m][i*2+1];}
        R32(0x5550)=(u32)bases[m];R32(0x5554)=(u32)groups[m];R16(0x555C)=COUNTS[m];
        if(m==0)text(1,"ABS");if(m==1)text(1,"S X");if(m==2)text(1,"S Y");if(m==3)text(1,"EUL");
        installed=m;
    }
    R8(0x5560)=(R8(0x6F82)&8)?1:0;
    ((void (*)(void))0x6700)();
    if(pipeline){((void (*)(void))(0x4300+m*0x500))();}
    else{
        ((void (*)(void))((m==0)?0x6500:0x6400))();
        ((void (*)(void))(0x5800+m*0x300))();
    }
    R16(0x5500)=m;R16(0x5502)=COUNTS[m];R16(0x5504)=++frames;R16(0x5508)=pipeline;
    if(R16(0x57FE)!=0xA55A||R16(0x66FE)!=0x5AA5)R16(0x5506)=1;
    num(4,COUNTS[m]);num(7,(u16)R32(0x5510));num(10,R16(0x5506));
    if(pipeline)text(16,"FUS");else text(16,"BUF");
    R16(0x551A)=R8(0x8009);
}
static void copy(u32 dst,const u8 __far *src,u16 n)
{
    u16 i;for(i=0;i<n;++i){R8(dst+i)=src[i];if((i&63)==0)R8(0x6F)=0x4E;}
}
static void text(u16 row,const char __far *s)
{
    u16 cell=row*32+17;while(*s)R16(0x9000+cell++*2)=(u16)((u8)*s++-32+448);
}
static void num(u16 row,u16 n)
{
    R16(0x9000+(row*32+17)*2)=448+16+(n/100)%10;
    R16(0x9000+(row*32+18)*2)=448+16+(n/10)%10;
    R16(0x9000+(row*32+19)*2)=448+16+n%10;
}
