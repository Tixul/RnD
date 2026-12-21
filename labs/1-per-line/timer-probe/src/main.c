/* TIMER_PROBE: automatic console diagnostics. No sprite multiplexing.
 * BIOS VBlank only counts frames, pets watchdog and rearms one-shot tests.
 * Timer0 tests use C/ROM, ASM/ROM, ASM/RAM; an ordinary RAM call is separate.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#include "font.h"
extern const u8 __far irq_canary[],irq_canary_end[],call_canary[],call_canary_end[];
static volatile u16 frames,test,enabled,age,first_line,last_line,begin_count,end_count;
static u16 seen,done,previous;
static u16 results[14];
static void __interrupt vblank(void);
static void __interrupt timer0(void);
static void configure(u16 n);
static void text(u16 row,const char __far *s);
static void number(u16 row,u16 n);
static void hexbyte(u16 cell,u8 n);
static void nibble(u16 cell,u8 n);

void main(void)
{
    u16 i;
    frames=0;test=0;enabled=0;age=0;first_line=255;last_line=255;
    seen=0;begin_count=0;end_count=0;done=0;previous=0;
    for(i=0;i<14;++i)results[i]=65535;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<64;++i)R16(0x5500+i*2)=0;
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<8;++i)R16(0xA000+i*2)=0;
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8282)=0xFFF;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8118)=0x80;
    /* K1GE 3-4-4 documents bit6=HI.E; K2GE calls this area reserved.
     * The final three rows explicitly compare bit6 enabled vs disabled. */
    R8(0x8000)=0x80;
    for(i=0;i<(u16)(irq_canary_end-irq_canary);++i)R8(0x5800+i)=irq_canary[i];
    for(i=0;i<(u16)(call_canary_end-call_canary);++i)R8(0x5900+i)=call_canary[i];
    R16(0x5504)=(u16)(irq_canary_end-irq_canary);
    R16(0x5506)=(u16)(call_canary_end-call_canary);
    R16(0x5508)=0;
    for(i=0;i<R16(0x5504);++i)if(R8(0x5800+i)!=irq_canary[i])++R16(0x5508);
    for(i=0;i<R16(0x5506);++i)if(R8(0x5900+i)!=call_canary[i])++R16(0x5508);
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R32(0x6FD4)=(u32)timer0;
    text(0,"TIMER PROBE 2");text(1,"AUTO 18S A RESTART");
    text(3,"0 INT C L3");text(4,"1 HINT C L3");text(5,"2 HINT C L4");
    text(6,"3 H32 C L4");text(7,"4 ONE C L4");text(8,"5 CHAIN C L4");
    text(9,"6 ONE ASM ROM");text(10,"7 ONE ASM RAM");text(11,"8 INT ASM RAM");
    text(12,"9 CALL RAM");text(13,"A H32 C L5");
    text(14,"B HINT C HI1");text(15,"C ONE RAM HI1");text(16,"D CHAIN HI1");
    text(17,"TEST   LV   COPY");
    text(18,"WAIT");
    __asm(" db 0x06,0x00");
    configure(0);
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;
            if((R8(0x6F82)&0x10)&&!(previous&0x10)){
                R8(0x20)=0x80;enabled=0;done=0;
                for(i=0;i<14;++i){results[i]=65535;text(3+i,"                    ");}
                text(3,"0 INT C L3");text(4,"1 HINT C L3");text(5,"2 HINT C L4");
                text(6,"3 H32 C L4");text(7,"4 ONE C L4");text(8,"5 CHAIN C L4");
                text(9,"6 ONE ASM ROM");text(10,"7 ONE ASM RAM");text(11,"8 INT ASM RAM");
                text(12,"9 CALL RAM");text(13,"A H32 C L5");
                text(14,"B HINT C HI1");text(15,"C ONE RAM HI1");text(16,"D CHAIN HI1");configure(0);
            }
            previous=R8(0x6F82);
            if(!done && age>=72){
                enabled=0;R8(0x20)=0x80;
                results[test]=(u16)(end_count-begin_count);
                R16(0x5520+test*2)=results[test];number(3+test,results[test]);
                if(test==13){done=1;text(18,"DONE - NOTE RESULTS");}
                else configure(test+1);
            }
            R16(0x550A)=test;R16(0x550C)=done;R16(0x550E)=frames;
            R16(0x5510)=first_line;R16(0x5512)=last_line;
            if(!done && (frames&7)==0){
                hexbyte(17*32+5,(u8)test);hexbyte(17*32+10,R8(0x73));hexbyte(17*32+17,(u8)R16(0x5508));
            }
        }
    }
}

static void configure(u16 n)
{
    enabled=0;R8(0x20)=0x80;
    /* Mask CPU IRQ delivery only while replacing vectors and BIOS levels. */
    __asm(" db 0x06,0x07");
    test=n;age=0;first_line=255;last_line=255;
    R8(0x8000)=n>=11?0xC0:0x80;
    R16(0x5500)=0;R16(0x5502)=0;begin_count=0;
    R8(0x29)=(u8)(R8(0x29)&0xFE);
    R8(0x24)=(n==0||n==8)?1:0; /* internal fT1, 128 clocks < one frame */
    R8(0x22)=(n==0||n==8)?128:((n==3||n==10)?32:1);
    if(n==6)R32(0x6FD4)=(u32)irq_canary;
    else if(n==7||n==8||n==12)R32(0x6FD4)=0x5800;
    else R32(0x6FD4)=(u32)timer0;
    if(n<2){__asm("ldb rb3,3");}
    else if(n==10){__asm("ldb rb3,5");}
    else{__asm("ldb rb3,4");}
    __asm("ldb rc3,2");__asm("ldb rw3,4");__asm("swi 1");
    enabled=1;
    if(n<4||n==8||n==10||n==11)R8(0x20)=0x81;
    __asm(" db 0x06,0x00");
    text(18,"RUNNING             ");
}
static void __interrupt vblank(void)
{
    R8(0x6F)=0x4E;++frames;
    if(enabled){
        ++age;
        if(age==12)begin_count=(test==9?R16(0x5502):R16(0x5500));
        if(age>=72){
            enabled=0;R8(0x20)=0x80;
            end_count=(test==9?R16(0x5502):R16(0x5500));
        }else if(test==9)((void (*)(void))0x5900)();
        else if((test>=4 && test<=8)||test==12||test==13){
            R8(0x20)=0x80;
            R8(0x22)=(test==8)?128:34;
            R8(0x20)=0x81;
        }
    }
}
static void __interrupt timer0(void)
{
    ++R16(0x5500);
    last_line=R8(0x8009);if(first_line==255)first_line=last_line;
    if(test==4)R8(0x20)=0x80;
    if(test==5||test==13){
        if((R16(0x5500)%12)==0)R8(0x20)=0x80;
        else R8(0x22)=8;
    }
}
static void text(u16 row,const char __far *s)
{
    u16 cell=row*32;
    while(*s)R16(0x9000+cell++*2)=(u16)((u8)*s++-32+448);
}
static void number(u16 row,u16 n)
{
    u16 cell=row*32+15;
    R16(0x9000+cell*2)=448+16+(n/1000)%10;
    R16(0x9002+cell*2)=448+16+(n/100)%10;
    R16(0x9004+cell*2)=448+16+(n/10)%10;
    R16(0x9006+cell*2)=448+16+n%10;
}
static void nibble(u16 cell,u8 n)
{
    R16(0x9000+cell*2)=(u16)(448+(n<10?16+n:33+n-10));
}
static void hexbyte(u16 cell,u8 n)
{
    nibble(cell,(u8)(n>>4));nibble(cell+1,(u8)(n&15));
}
