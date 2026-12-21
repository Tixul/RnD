/* Joint OAM/palette lifetime scheduling. Scripted trajectories, no flicker.
 * 5000..5329 event queue, 5500 telemetry, 5800 IRQ, 5900 copy kernel.
 * The ordinary main loop is available between sparse timer interrupts.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#include "data.h"
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
extern const u8 __far raster_irq[],raster_irq_end[],copy_words[],copy_words_end[],init_channels[],init_channels_end[];
extern const u8 __far group_irq[],group_irq_end[];
static volatile u16 frame, phase, paused, stress, mode;
static void __interrupt vblank(void);
static void text(u16 cell,const char __far *s);
static void number2(u16 cell,u16 n);

void main(void)
{
    u16 i,c,j,seen;
    u8 keys,previous;
    volatile u16 sink;
    frame=0;phase=0;paused=0;stress=0;mode=1;previous=0;sink=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;
    R16(0xB8)=0xAAAA;
    for(i=0;i<32;++i)R16(0x5500+i*2)=0;
    R16(0x5536)=1; /* Direct single-pass ROM events; DOWN selects copied RAM. */
    R16(0x553A)=1; /* Structured affine XY jobs; RIGHT selects generic words. */
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<4096;++i){R16(0xA000+i*2)=0;if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<32;++i)R16(0xA010+i*2)=TILES[i];
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    for(c=0;c<CHANNELS;++c)for(j=0;j<4;++j){
        R16(0x8800+(c*4+j)*4)=0x1801+j;
        R8(0x8C00+c*4+j)=(u8)c;
    }
    /* 32 permanent sprites coexist with 128 multiplexed placements. A blue
     * column covers every visible line: no globally empty sprite band. */
    for(i=0;i<8;++i)R16(0xA060+i*2)=0x5555;
    R16(0x827A)=0xF00;
    for(i=0;i<32;++i){
        R16(0x8880+i*4)=0x1806;
        R16(0x8882+i*4)=(i<19)?(u16)(152|((i*8)<<8)):(u16)(144|(((i-19)*11)<<8));
        R8(0x8C20+i)=15;
    }
    for(i=0;i<(u16)(raster_irq_end-raster_irq);++i)R8(0x5800+i)=raster_irq[i];
    for(i=0;i<(u16)(copy_words_end-copy_words);++i)R8(0x5900+i)=copy_words[i];
    for(i=0;i<(u16)(init_channels_end-init_channels);++i)R8(0x5940+i)=init_channels[i];
    for(i=0;i<(u16)(group_irq_end-group_irq);++i)R8(0x5A00+i)=group_irq[i];
    R16(0x8282)=0xFFF;R16(0x8302)=0x111;
    /* A checkerboard background stays visible through every alpha-zero pixel. */
    for(i=0;i<8;++i)R16(0xA050+i*2)=(i&1)?0x1111:0x4444;
    for(i=0;i<640;++i)R16(0x9800+i*2)=5;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8020)=0;R8(0x8021)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R32(0x6FD4)=0x5800;
    /* K1GE interrupt control 3-4-4: preserve VBlank permission and set HI.E.
     * K2GE's reservation wording makes console A/B qualification essential.
     * Local core TI0 pulses ignore bit6, so its successful run cannot test it. */
    R8(0x24)=0;R8(0x29)=(u8)(R8(0x29)&0xFE);R8(0x8000)=0xC0;
    /* Official 8Bit.txt H-int Setting: the BIOS must install Timer0's level.
     * Direct INTET01 writes worked in HLE but did not arm IRQs on the console.
     * Timer0 is stopped and interrupts remain masked during this system call. */
    __asm("ldb rb3,3");
    __asm("ldb rc3,2");
    __asm("ldb rw3,4");
    __asm("swi 1");
    text(18*32,"I00/24 M1 G1 R");
    __asm(" db 0x06,0x00");
    seen=frame;
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frame){
            seen=frame;keys=R8(0x6F82);
            if((keys&0x10)&&!(previous&0x10))paused^=1;
            if((keys&0x20)&&!(previous&0x20))stress^=1;
            if((keys&0x40)&&!(previous&0x40))mode^=1;
            if((keys&0x01)&&!(previous&0x01))R16(0x5534)^=1;
            if((keys&0x02)&&!(previous&0x02))R16(0x5536)^=1;
            if((keys&0x08)&&!(previous&0x08))R16(0x553A)^=1;
            previous=keys;
        }
        if(stress){sink=R16(0x8800);sink=R16(0xA010);}
    }
}

static void __interrupt vblank(void)
{
    u16 i,c,j,base,p;
    R16(0x5530)=R16(0x8008);
    R8(0x6F)=0x4E;R8(0x20)=0x80;
    R16(0x5506)=R16(0x5504);
    R16(0x550C)=R16(0x550A); /* previous prepared phase, completed frame */
    R16(0x550E)=R16(0x5510); /* previous prepared mode */
    R16(0x553E)=R16(0x553C);R16(0x553C)=R16(0x553A);
    if(!paused)phase=(phase+1)&63;
    p=phase;R16(0x550A)=p;R16(0x5510)=mode;
    base=p*CHANNELS*7;
    if(R16(0x5534)){
        for(c=0;c<CHANNELS;++c){
            for(j=0;j<3;++j)R16(0x8202+c*8+j*2)=INITIAL[base++];
            for(j=0;j<4;++j)R16(0x8802+(c*4+j)*4)=INITIAL[base++];
        }
    }else{
        R32(0x5528)=(u32)&INITIAL[base];
        ((void (*)(void))0x5940)();
    }
    if(R16(0x553A)){
        R32(0x6FD4)=0x5A00;
        R32(0x5520)=(u32)&GROUP_EVENTS[GROUP_START[p]*7];
        R16(0x5524)=GROUP_COUNT[p]*7;
        R16(0x5512)=GROUP_COUNT[p];
        R8(0x22)=(u8)GROUP_FIRST[p];
    }else{
        R32(0x6FD4)=0x5800;
        R32(0x5520)=(u32)&EVENTS[EVENT_START[p]*9];
        R16(0x5524)=EVENT_COUNT[p]*9;
        R16(0x5512)=EVENT_COUNT[p];
        R8(0x22)=(u8)FIRST_DELAY[p];
    }
    if(R16(0x5536))R32(0x5500)=R32(0x5520);
    else{
        ((void (*)(void))0x5900)();
        R32(0x5500)=0x5000;
    }
    R16(0x5504)=0;
    R16(0x5514)=R8(0x8009);
    R16(0x5516)=stress;R16(0x5518)=paused;
    text(18*32,"I");number2(18*32+1,R16(0x5506));
    text(18*32+3,"/");
    number2(18*32+4,R16(0x550E)?(R16(0x553E)?GROUP_COUNT[R16(0x550C)]:EVENT_COUNT[R16(0x550C)]):0);
    text(18*32+6," M");R16(0x9000+(18*32+8)*2)=448+16+mode;
    text(18*32+9," G");R16(0x9000+(18*32+11)*2)=448+16+R16(0x553A);
    text(18*32+12,R16(0x5536)?" R":" C");
    if(mode)R8(0x20)=0x81;
    R16(0x5508)=++frame;
    R16(0x5532)=R16(0x8008);
}
static void text(u16 cell,const char __far *s)
{
    while(*s)R16(0x9000+cell++*2)=(u16)((u8)*s++-32+448);
}
static void number2(u16 cell,u16 n)
{
    R16(0x9000+cell*2)=448+16+(n/10)%10;
    R16(0x9000+(cell+1)*2)=448+16+n%10;
}
