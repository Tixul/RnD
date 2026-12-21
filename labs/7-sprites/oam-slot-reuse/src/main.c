/* One recycled OAM slot, plus an uninterrupted column of 19 fixed sprites.
 * CONFIG u16: 5400 mode, 5402 line, 5404 stress, 5406 autosweep, 5408 full OAM.
 * Modes: 0 two-slot reference, 1 DMA XY word, 2 DMA full dword, 3 CPU XY.
 * Probes arbitration on hardware; emulator output alone cannot certify it.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define CONFIG ((volatile u16 *)0x5400)
#define STATS ((volatile u16 *)0x5500)
#define MAP ((volatile u16 *)0x9000)
extern void arm_xy(void), arm_full(void);
extern u16 dma_remaining(void);
static volatile u16 frames, cpu_raster, cpu_count;
static u16 density_seen;
static void __interrupt vblank(void);
static void __interrupt timer0(void);
static void text(u16 cell,const char __far *s);
static void num3(u16 cell,u16 v);
static void shutdown_check(void);

void main(void)
{
    u16 i,y,seen;
    u8 previous,keys;
    volatile u16 sink;
    frames=0; cpu_raster=65535; cpu_count=0; previous=0; sink=0; density_seen=65535;
    CONFIG[0]=1; CONFIG[1]=64; CONFIG[2]=0; CONFIG[3]=0;
    CONFIG[4]=0;
    for(i=0;i<16;++i) STATS[i]=0;
    R8(0x5520)=0;
    R8(0x20)=0x80; R8(0x73)=0; R8(0x74)=0;
    R8(0x79)=0; R8(0x7A)=0;
    R8(0x7C)=0; R8(0x7D)=0; R8(0x7E)=0; R8(0x7F)=0;
    R16(0xB8)=0xAAAA;
    for(i=0;i<1024;++i) { MAP[i]=0; R16(0x9800+i*2)=0; }
    for(i=0;i<32;++i) R16(0xA000+i*2)=0;
    for(i=0;i<8;++i) {
        R16(0xA010+i*2)=0x5555;
        R16(0xA020+i*2)=0xAAAA;
        R16(0xA030+i*2)=0xFFFF;
    }
    for(i=0;i<sizeof(FONT);++i) {
        R8(0xA100+i)=FONT[i];
        if((i&63)==0) R8(0x6F)=0x4E;
    }
    for(i=0;i<128;++i) R16(0x8800+i*2)=0;
    for(i=0;i<64;++i) R8(0x8C00+i)=0;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8202)=0x00F; R16(0x8204)=0x0F0; R16(0x8206)=0xF00;
    R16(0x8282)=0xFFF;
    /* Blue witness occupies x=152..159 on EVERY visible line. No global gap. */
    for(y=0;y<19;++y) {
        R16(0x8808+y*4)=0x1803;
        R16(0x880A+y*4)=(u16)((y*8)<<8)|152;
    }
    R16(0x5000)=0x6850; /* x=80,y=104 */
    *(volatile u32 *)0x5004=0x68501802; /* tile2, priority3, x80,y104 */
    R8(0x8002)=0; R8(0x8003)=0; R8(0x8004)=160; R8(0x8005)=152;
    R8(0x8030)=0; R8(0x8032)=0; R8(0x8033)=0;
    R8(0x8034)=0; R8(0x8035)=0; R8(0x8012)=0;
    R8(0x8020)=0; R8(0x8021)=0; R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    *(volatile u32 *)0x6FCC=(u32)vblank;
    *(volatile u32 *)0x6FD4=(u32)timer0;
    R8(0x24)=0; R8(0x8000)=0x80;
    text(0,"OAM SLOT 0"); text(32,"MODE     LINE");
    text(16*32,"A MODE B STRESS"); text(17*32,"ARROWS LINE");
    __asm(" db 0x06, 0x00");
    seen=frames;
    for(;;) {
        shutdown_check();
        if(seen!=frames) {
            seen=frames; keys=R8(0x6F82);
            if((keys&0x30)==0x30 && (previous&0x30)!=0x30) CONFIG[4]^=1;
            else {
                if((keys&0x10) && !(previous&0x10)) CONFIG[0]=(u16)((CONFIG[0]+1)&3);
                if((keys&0x20) && !(previous&0x20)) CONFIG[2]^=1;
            }
            if((keys&0x08) && !(previous&0x08) && CONFIG[1]<150) ++CONFIG[1];
            if((keys&0x04) && !(previous&0x04) && CONFIG[1]>0) --CONFIG[1];
            if((keys&0x01) && !(previous&0x01) && CONFIG[1]<=142) CONFIG[1]+=8;
            if((keys&0x02) && !(previous&0x02) && CONFIG[1]>=8) CONFIG[1]-=8;
            if((keys&0x40) && !(previous&0x40)) CONFIG[3]^=1;
            previous=keys;
            if(CONFIG[3] && (seen&31)==0) {
                if(CONFIG[1]>=150) CONFIG[1]=0; else ++CONFIG[1];
            }
            /* UI refresh only in the blanking period, every eighth frame. */
            if((seen&7)==0 && R8(0x8009)>=152) {
                num3(32+5,CONFIG[0]); num3(32+14,CONFIG[1]);
                num3(18*32,CONFIG[2]); num3(18*32+5,CONFIG[3]);
                num3(18*32+10,CONFIG[4]);
            }
        }
        if(CONFIG[2]) { sink=R16(0x8808); sink=R16(0xA030); }
    }
}

static void __interrupt vblank(void)
{
    u16 mode,line,i,x,y,full;
    R8(0x6F)=0x4E; R8(0x20)=0x80; R8(0x7C)=0; R8(0x73)=0;
    STATS[0]=++frames; STATS[3]=dma_remaining();
    STATS[4]=R16(0x8800); STATS[5]=R16(0x8802);
    STATS[6]=cpu_raster; STATS[7]=cpu_count;
    STATS[8]=(u16)R8(0x8010); /* sample only; not a whole-frame overrun latch */
    cpu_raster=65535; cpu_count=0;
    mode=(u16)(CONFIG[0]&3); line=CONFIG[1]; if(line>150) line=150;
    STATS[1]=mode; STATS[2]=line; STATS[9]=CONFIG[2];
    full=CONFIG[4] ? 1 : 0; STATS[10]=full;
    /* Extra 43 fixed sprites updated only when density changes. The first 19
     * remain the full-height witness. Full mode uses all 64 physical entries. */
    if(full!=density_seen) {
        for(i=0;i<43;++i) {
            x=(u16)(112+(i&3)*8); y=(u16)((i>>2)*8);
            R16(0x8854+i*4)=full ? 0x1803 : 0;
            R16(0x8856+i*4)=(u16)(y<<8)|x;
        }
        density_seen=full;
    }
    R16(0x8800)=0x1801; R16(0x8802)=0x2028; /* top: x40,y32 */
    R16(0x8804)=0; R16(0x8806)=0;
    R8(0x22)=(u8)(line+2); /* HINT at 198 then 0..150; match N+2 -> line N */
    if(mode==0) { R16(0x8804)=0x1801; R16(0x8806)=0x6850; }
    else if(full) { R16(0x8804)=0x1803; R16(0x8806)=0x5088; }
    STATS[11]=full ? (mode ? 63 : 62) : 19;
    if(mode==1) arm_xy();
    if(mode==2) arm_full();
    if(mode==3) R8(0x73)=0x09;
    if(mode) R8(0x20)=0x81;
}
static void __interrupt timer0(void)
{
    R8(0x20)=0x80;
    cpu_raster=R16(0x8008);
    R16(0x8802)=0x6850;
    ++cpu_count;
}
static void shutdown_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
    }
}
static void text(u16 cell,const char __far *s)
{
    while(*s) MAP[cell++]=(u16)((u8)*s++-32+16);
}
static void num3(u16 cell,u16 v)
{
    MAP[cell]=(u16)(32+(v/100)%10);
    MAP[cell+1]=(u16)(32+(v/10)%10);
    MAP[cell+2]=(u16)(32+v%10);
}
