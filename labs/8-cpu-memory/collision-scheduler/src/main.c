typedef unsigned char u8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#include "data.h"
#include "font.h"
extern const u8 __far linear[],linear_end[],deadline[],deadline_end[],wheel[],wheel_end[],evaluate[],evaluate_end[];
extern const u8 __far motion[],motion_end[],init_deadline[],init_deadline_end[],init_wheel[],init_wheel_end[],work[],work_end[];
extern void publication(void);
extern const u8 __far motion_fast[],motion_fast_end[];
static volatile u16 frames;
static u16 engine,scene,previous,ui_engine,ui_scene,resets,fast,ui_fast;
static void __interrupt vblank(void);
static void copy(u32 dst,const u8 __far *src,u16 n);
static void text(u16 row,const char __far *s);
static void num(u16 cell,u16 n);
static void load_scene(void);
static void reset_schedule(void);
static void hero_step(void);

void main(void)
{
    u16 i,seen,keys,reload,invalidate,hits;
    frames=0;engine=0;scene=0;previous=0;ui_engine=65535;ui_scene=65535;resets=0;fast=0;ui_fast=65535;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<64;++i)R16(0x5500+i*2)=0;
    for(i=0;i<2048;++i)R8(0x4800+i)=0;
    copy(0x5800,linear,(u16)(linear_end-linear));copy(0x5B00,deadline,(u16)(deadline_end-deadline));
    copy(0x5E00,wheel,(u16)(wheel_end-wheel));copy(0x6200,evaluate,(u16)(evaluate_end-evaluate));
    copy(0x6500,motion,(u16)(motion_end-motion));copy(0x6700,init_deadline,(u16)(init_deadline_end-init_deadline));
    copy(0x6780,init_wheel,(u16)(init_wheel_end-init_wheel));copy(0x6900,work,(u16)(work_end-work));
    copy(0x6600,motion_fast,(u16)(motion_fast_end-motion_fast));
    R16(0x57FE)=0xA55A;R16(0x69FE)=0x5AA5;
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<8;++i)R16(0xA000+i*2)=0;
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8282)=0xFFF;R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8118)=0x80;R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R8(0x8000)=0xC0;
    text(0,"CPU COLLISION 128   ");text(6,"WORK 000 HIT 000    ");text(8,"ERR 000 RESET 000   ");
    text(10,"TICK 000 CLOCK 000  ");text(12,"A ENGINE UP SCENE  ");text(14,"OPTION TELEPORT    ");
    text(18,"LOGIC ONLY NO SPMUX ");
    load_scene();seen=frames;
    __asm(" db 0x06,0x00");
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;keys=R8(0x6F82);reload=0;invalidate=(R32(0x5514)==0);
            if((keys&0x10)&&!(previous&0x10)){engine=(engine+1)%3;reload=1;}
            if((keys&0x01)&&!(previous&0x01)){scene=(scene+1)&3;reload=1;}
            if((keys&0x02)&&!(previous&0x02)){fast^=1;reload=1;}
            if(reload){load_scene();seen=frames;invalidate=1;}
            previous=keys;R16(0x5508)=(R16(0x5508)+1)&255;
            ((void (*)(void))(fast?0x6600:0x6500))();hero_step();
            if(scene==3){R16(0x5570)=(R16(0x5508)&1)?1280:6400;R16(0x5572)=1216;invalidate=1;}
            if((keys&0x40)&&!(R16(0x5530)&0x40)){
                R16(0x5570)=(R16(0x5570)>(R16(0x5558)+R16(0x555A))/2)?R16(0x5558):R16(0x555A);invalidate=1;
            }
            R16(0x5530)=keys;
            if(invalidate)reset_schedule();
            if(engine==0)hits=((u16 (*)(void))0x5800)();
            else if(engine==1)hits=((u16 (*)(void))0x5B00)();
            else hits=((u16 (*)(void))0x5E00)();
            R16(0x5500)=engine;R16(0x5502)=scene;R16(0x5504)=hits;R16(0x550C)=resets;
            R16(0x5532)=fast;
            if(R16(0x57FE)!=0xA55A||R16(0x69FE)!=0x5AA5)R16(0x5506)=1;
            ++R32(0x5514);publication();
        }
        ((void (*)(void))0x6900)();++R32(0x5540);
    }
}
static void load_scene(void)
{
    u16 i,j;
    for(i=0;i<8;++i)R16(0x5550+i*2)=BOUNDS[scene*8+i];
    for(i=0;i<128;++i){
        for(j=0;j<4;++j)R16(0x4800+i*16+j*2)=ACTORS[scene*512+i*4+j];
        for(j=8;j<16;++j)R8(0x4800+i*16+j)=0;
        if((i&15)==0)R8(0x6F)=0x4E;
    }
    R16(0x5570)=(R16(0x5558)+R16(0x555A))/2;R16(0x5572)=(R16(0x555C)+R16(0x555E))/2;
    R16(0x5574)=32;R16(0x5576)=16;
    R16(0x5508)=0;R32(0x5514)=0;resets=0;
}
static void reset_schedule(void)
{
    if(engine==1)((void (*)(void))0x6700)();
    if(engine==2)((void (*)(void))0x6780)();
    ++resets;
}
static void hero_step(void)
{
    s16 p,v;u16 i;
    for(i=0;i<2;++i){
        v=(s16)R16(0x5574+i*2);p=(s16)R16(0x5570+i*2)+v;
        if(p<(s16)R16(0x5558+i*4)){p=(s16)R16(0x5558+i*4);v=-v;}
        else if(p>(s16)R16(0x555A+i*4)){p=(s16)R16(0x555A+i*4);v=-v;}
        R16(0x5570+i*2)=(u16)p;R16(0x5574+i*2)=(u16)v;
    }
}
static void __interrupt vblank(void)
{
    R8(0x6F)=0x4E;R32(0x5510)=R32(0x5540);R32(0x5540)=0;R16(0x550E)=++frames;
    if(ui_engine!=engine){
        if(engine==0)text(2,"LINEAR             ");if(engine==1)text(2,"DEADLINE           ");if(engine==2)text(2,"TIME WHEEL         ");ui_engine=engine;
    }
    if(ui_scene!=scene){
        if(scene==0)text(4,"FAR                ");if(scene==1)text(4,"SCREEN             ");if(scene==2)text(4,"DENSE              ");if(scene==3)text(4,"JUMP EVERY FRAME   ");ui_scene=scene;
    }
    if(ui_fast!=fast){if(fast)text(16,"LOCAL FAST DOWN=GEN ");else text(16,"GENERAL DOWN=FAST   ");ui_fast=fast;}
    num(6*32+5,(u16)R32(0x5510));num(6*32+13,R16(0x5504));num(8*32+4,R16(0x5506));
    num(8*32+14,resets);num(10*32+5,(u16)R32(0x5514));num(10*32+15,R16(0x5508));
}
static void copy(u32 dst,const u8 __far *src,u16 n)
{
    u16 i;for(i=0;i<n;++i){R8(dst+i)=src[i];if((i&63)==0)R8(0x6F)=0x4E;}
}
static void text(u16 row,const char __far *s)
{
    u16 cell=row*32;while(*s)R16(0x9000+cell++*2)=(u16)((u8)*s++-32+448);
}
static void num(u16 cell,u16 n)
{
    R16(0x9000+cell*2)=448+16+(n/100)%10;
    R16(0x9002+cell*2)=448+16+(n/10)%10;
    R16(0x9004+cell*2)=448+16+n%10;
}
