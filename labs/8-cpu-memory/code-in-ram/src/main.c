/* CPU ROM/RAM A/B benchmark. No C runtime: all globals explicitly initialized.
 * Fixed regions: telemetry 5400..54FF, data 5600..567F, code 5800..5BFF.
 * ROM and RAM execute byte-identical kernels via the SAME indirect-call path.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef u16 (*Kernel)(void);
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define MAP ((volatile u16 *)0x9000)
#define DATA ((volatile u16 *)0x5600)
#define HEADER ((volatile u16 *)0x5400)
#define ROW(n) ((volatile u16 *)(0x5420+(u16)(n)*32))
extern u16 kern_base(void), kern_alu(void), kern_move(void), kern_branch(void);
extern const u8 __far kern_base_end[], kern_alu_end[], kern_move_end[], kern_branch_end[];
static Kernel rom_fn[4];
static volatile u16 ticks;
static u16 sizes[4];
static void __interrupt vblank(void);
static void text(u16 cell, const char __far *s);
static void number(u16 cell, u16 value);
static void draw(void);
static void pass(void);
static void power_check(void);
static u16 measure(Kernel fn, volatile u16 *result);

void main(void)
{
    u16 i, n, length, last;
    u8 previous, keys, automatic;
    const u8 __far *source;
    volatile u8 *dest;
    ticks=0; previous=0; automatic=1;
    R8(0x20)=0x80; R8(0x73)=0; R8(0x74)=0;
    R8(0x79)=0; R8(0x7A)=0;
    R8(0x7C)=0; R8(0x7D)=0; R8(0x7E)=0; R8(0x7F)=0;
    R16(0xB8)=0xAAAA;
    for(i=0;i<128;++i) R16(0x5400+i*2)=0;
    rom_fn[0]=kern_base; rom_fn[1]=kern_alu;
    rom_fn[2]=kern_move; rom_fn[3]=kern_branch;
    sizes[0]=(u16)((u32)kern_base_end-(u32)kern_base);
    sizes[1]=(u16)((u32)kern_alu_end-(u32)kern_alu);
    sizes[2]=(u16)((u32)kern_move_end-(u32)kern_move);
    sizes[3]=(u16)((u32)kern_branch_end-(u32)kern_branch);
    HEADER[0]=0x5244; HEADER[1]=1; HEADER[4]=1;
    for(n=0;n<4;++n) {
        length=sizes[n];
        ROW(n)[0]=length; ROW(n)[5]=65535; ROW(n)[7]=65535;
        if(length==0 || length>256) { HEADER[3] |= 1; continue; }
        source=(const u8 __far *)rom_fn[n];
        dest=(volatile u8 *)(0x5800+n*256);
        for(i=0;i<length;++i) dest[i]=source[i];
        for(i=0;i<length;++i) if(dest[i]!=source[i]) HEADER[3] |= 2;
    }
    for(i=0;i<1024;++i) { MAP[i]=0; R16(0x9800+i*2)=0; }
    for(i=0;i<sizeof(FONT);++i) {
        R8(0xA000+i)=FONT[i];
        if((i&63)==0) R8(0x6F)=0x4E;
    }
    for(i=0;i<128;++i) R16(0x8800+i*2)=0;
    for(i=0;i<64;++i) R8(0x8C00+i)=0;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8282)=0x0FFF;
    R8(0x8002)=0; R8(0x8003)=0; R8(0x8004)=160; R8(0x8005)=152;
    R8(0x8030)=0; R8(0x8032)=0; R8(0x8033)=0;
    R8(0x8034)=0; R8(0x8035)=0; R8(0x8012)=0;
    R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    *(volatile u32 *)0x6FCC=(u32)vblank;
    R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00");
    text(1,"CPU ROM / RAM");
    text(2*32,"ID ROM   RAM   X100");
    text(12*32,"0 BASE 1 ALU");
    text(13*32,"2 MOVE 3 BRANCH");
    text(15*32,"A RUN  B AUTO");
    text(16*32,"TIMES IN CPU CLOCKS");
    text(17*32,"X100=ROM/RAM *100");
    last=ticks;
    for(;;) {
        power_check();
        keys=R8(0x6F82);
        if((keys&0x20) && !(previous&0x20)) automatic^=1;
        if(((keys&0x10) && !(previous&0x10)) ||
           (automatic && (u16)(ticks-last)>=60) || HEADER[2]==0) {
            if(!(HEADER[3]&3)) pass();
            last=ticks;
            /* Refresh the small display in VBlank; no workload in its ISR. */
            while(R8(0x8009)<152) { power_check(); }
            draw();
        }
        HEADER[4]=automatic;
        previous=keys;
    }
}

static void __interrupt vblank(void) { R8(0x6F)=0x4E; ++ticks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3"); __asm("ldb rw3, 0"); __asm("swi 1");
    }
}

static u16 measure(Kernel fn, volatile u16 *result)
{
    u16 t0,t1,va,vb,delta,ha,hb;
    __asm(" db 0x06, 0x07");
    R8(0x6F)=0x4E;
    while(R8(0x8009)!=198) { }
    while(R8(0x8009)!=0) { }
    t0=R16(0x8008);
    *result=fn();
    t1=R16(0x8008);
    __asm(" db 0x06, 0x00");
    va=(u16)(t0>>8); vb=(u16)(t1>>8);
    ha=(u16)(t0&255); hb=(u16)(t1&255);
    if(vb>=va) delta=(u16)(vb-va); else delta=(u16)(vb+199-va);
    /* Each sample is shorter than 127 scanlines, so the result fits u16. */
    return (u16)(delta*515+ha*4-hb*4);
}

static void pass(void)
{
    u16 n,i,which,cycles,result,expected;
    volatile u16 *row;
    Kernel fn;
    for(n=0;n<4;++n) {
        row=ROW(n);
        for(which=0;which<2;++which) {
            R16(0x55FE)=0xA55A; R16(0x5680)=0x5AA5;
            for(i=0;i<64;++i) DATA[i]=i;
            /* Reverse order on alternate passes; same code and call envelope. */
            i=(u16)(which^(HEADER[2]&1));
            fn=i ? (Kernel)(0x5800+n*256) : rom_fn[n];
            cycles=measure(fn,&result);
            row[1+i]=cycles; row[3+i]=result;
            if(cycles<row[5+i*2]) row[5+i*2]=cycles;
            if(cycles>row[6+i*2]) row[6+i*2]=cycles;
            expected=0;
            if(n==1) expected=512;
            if(n==2) expected=2464;
            if(n==3) expected=32;
            if(result!=expected) HEADER[3] |= 4;
            if(R16(0x55FE)!=0xA55A || R16(0x5680)!=0x5AA5) HEADER[3] |= 16;
            for(i=0;i<64;++i) {
                expected=i; if(n==2) expected=(u16)(i+7);
                if(DATA[i]!=expected) HEADER[3] |= 8;
            }
        }
        /* Verify that data updates did not overwrite the relocated code. */
        for(i=0;i<sizes[n];++i) {
            if(R8(0x5800+n*256+i)!=((const u8 __far *)rom_fn[n])[i]) HEADER[3] |= 32;
        }
    }
    ++HEADER[2];
}

static void text(u16 cell,const char __far *s)
{
    while(*s) { MAP[cell++]=(u16)((u8)*s++-32); }
}
static void number(u16 cell,u16 v)
{
    MAP[cell]=(u16)(16+(v/10000)%10);
    MAP[cell+1]=(u16)(16+(v/1000)%10);
    MAP[cell+2]=(u16)(16+(v/100)%10);
    MAP[cell+3]=(u16)(16+(v/10)%10);
    MAP[cell+4]=(u16)(16+v%10);
}
static void draw(void)
{
    u16 n,c,ratio;
    u32 product;
    volatile u16 *r;
    for(n=0;n<4;++n) {
        c=(u16)((4+n*2)*32); r=ROW(n);
        MAP[c]=(u16)(16+n);
        number(c+2,r[1]); number(c+8,r[2]);
        product=(u32)r[1]; product=(product<<6)+(product<<5)+(product<<2);
        ratio=0; if(r[2]) ratio=(u16)(product/(u32)r[2]);
        number(c+14,ratio);
    }
    text(32,"PASS"); number(32+5,HEADER[2]);
    text(32+11,"ERR"); number(32+15,HEADER[3]);
}
