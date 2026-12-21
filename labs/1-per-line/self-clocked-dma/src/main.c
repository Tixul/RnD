typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#include "data.h"
#include "font.h"
extern const u8 __far cpu_irq[],cpu_irq_end[],work[],work_end[];
extern void arm_dense(void),arm_sparse(void);
extern u16 remaining0(void),remaining1(void);
static volatile u16 frames,engine,profile,phase,paused,stress;
static void __interrupt vblank(void);
static void __interrupt unexpected(void);
static void text(u16 row,const char __far *s);
static void num(u16 cell,u16 n);

void main(void)
{
    u16 i,seen;
    u8 keys,previous;
    volatile u16 sink;
    frames=0;engine=2;profile=0;phase=0;paused=0;stress=0;previous=0;sink=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<64;++i)R16(0x5500+i*2)=0;
    R16(0x5600)=0;
    for(i=0;i<1024;++i){
        R16(0x9800+i*2)=((i&31)<10)?3:4;R16(0x9000+i*2)=0;
    }
    for(i=0;i<40;++i)R16(0xA000+i*2)=0;
    for(i=0;i<8;++i){
        R16(0xA010+i*2)=TILES[i];R16(0xA020+i*2)=0x5555;
        R16(0xA030+i*2)=0xAAAA;R16(0xA040+i*2)=0xFFFF;
    }
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8202)=0x08F;R16(0x8204)=0x3CF;R16(0x8206)=0xFFF;
    R16(0x827A)=0xF00;R16(0x8282)=0xFFF;
    for(i=0;i<63;++i){
        R16(0x8804+i*4)=0x1802;
        R16(0x8806+i*4)=(i<19)?(u16)(152|((i*8)<<8)):(u16)((120+((i-19)&3)*8)|(((i-19)>>2)*12)<<8);
        R8(0x8C01+i)=15;
    }
    for(i=0;i<(u16)(cpu_irq_end-cpu_irq);++i)R8(0x5800+i)=cpu_irq[i];
    for(i=0;i<(u16)(work_end-work);++i)R8(0x5B00+i)=work[i];
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8020)=0;R8(0x8021)=0;R8(0x8118)=0x80;
    R8(0x24)=0;R8(0x29)=(u8)(R8(0x29)&0xFE);R8(0x22)=1;R8(0x23)=1;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R32(0x6FD4)=0x5800;R32(0x6FD8)=(u32)unexpected;
    R8(0x8000)=0xC0;
    __asm("ldb rb3,3");__asm("ldb rc3,2");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,0");__asm("ldb rc3,3");__asm("ldb rw3,4");__asm("swi 1");
    __asm(" db 0x06,0x00");
    seen=frames;
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;keys=R8(0x6F82);
            if((keys&0x10)&&!(previous&0x10))engine=(engine+1)%3;
            if((keys&0x01)&&!(previous&0x01))profile=(profile+1)%4;
            if((keys&0x40)&&!(previous&0x40))paused^=1;
            if((keys&0x20)&&!(previous&0x20))stress^=1;
            previous=keys;
        }
        ((void (*)(void))0x5B00)();++R32(0x5540);
        if(stress){sink=R16(0x8800);sink=R16(0xA010);}
    }
}
static void __interrupt vblank(void)
{
    u16 p,index,i,oldprofile;
    R16(0x551C)=R16(0x8008);
    R8(0x6F)=0x4E;R8(0x20)=0x80;R8(0x7C)=0;R8(0x7D)=0;
    R16(0x5512)=remaining0();R16(0x5514)=remaining1();
    R16(0x552E)=R16(0x5504);R16(0x5504)=0;
    R16(0x550C)=R16(0x550A);R16(0x5510)=R16(0x550E);
    R16(0x5536)=R16(0x5534);
    R32(0x5518)=R32(0x5540);R32(0x5540)=0;
    if(!paused)phase=(phase+1)&31;
    p=profile;index=p*32+phase;
    R16(0x550A)=phase;R16(0x550E)=engine;R16(0x5534)=p;
    R16(0x552A)=stress;R16(0x552C)=paused;
    R32(0x5530)=p?0x8304:0x8800;
    if(p){R16(0x8800)=0;}
    else{R16(0x8304)=0x111;R16(0x8306)=0;}
    R32(R32(0x5530))=INITIAL[index];
    R32(0x5500)=(u32)&CPU_EVENTS[CPU_START[index]];
    R32(0x5520)=(u32)&CLOCKS[CLOCK_START[p]];
    R16(0x5528)=COUNT[p];
    R8(0x22)=(u8)(engine==1?1:FIRST[p]);R8(0x23)=1;
    if(engine==1){
        R32(0x5524)=(u32)&DENSE[index*152];arm_dense();
    }else if(engine==2){
        R32(0x5524)=(u32)&VALUES[VALUE_START[index]];arm_sparse();
    }
    if(engine==0)text(0,"CPU SPARSE       ");
    else if(engine==1)text(0,"DMA DENSE        ");
    else text(0,"DMA CLOCK        ");
    num(12,p);
    text(18,"I000 R000/000 W000  ");
    num(18*32+1,R16(0x552E));
    num(18*32+6,R16(0x5512));
    num(18*32+10,R16(0x5514));
    num(18*32+15,(u16)R32(0x5518));
    R16(0x5516)=R8(0x8009);
    R8(0x20)=(engine==2)?0x83:0x81;
    R16(0x5508)=++frames;
    R16(0x551E)=R16(0x8008);
}
static void __interrupt unexpected(void){++R16(0x5506);}
static void text(u16 row,const char __far *s)
{
    u16 cell=row*32;
    while(*s)R16(0x9000+cell++*2)=(u16)((u8)*s++-32+448);
}
static void num(u16 cell,u16 n)
{
    R16(0x9000+cell*2)=448+16+(n/100)%10;
    R16(0x9002+cell*2)=448+16+(n/10)%10;
    R16(0x9004+cell*2)=448+16+n%10;
}
