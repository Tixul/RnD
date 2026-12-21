typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#include "data.h"
#include "font.h"
extern const u8 __far cpu_irq[],cpu_irq_end[],work[],work_end[],initialise[],initialise_end[];
extern const u8 __far deform[],deform_end[];
extern const u8 __far deform_loop[],deform_loop_end[];
extern const u8 __far copy_a[],copy_a_end[],copy_b[],copy_b_end[];
extern u16 remaining0(void),remaining1(void);
static volatile u16 frames,engine,phase,paused,stress,compact;
static u16 installed;
static void __interrupt vblank(void);
static void __interrupt completed(void);
static void text(u16 row,const char __far *s);
static void num(u16 row,u16 n);
static void copy(u32 dst,const u8 __far *src,u16 n);

void main(void)
{
    u16 i,seen;u8 keys,previous;volatile u16 sink;
    frames=0;engine=1;phase=0;paused=0;stress=0;compact=0;installed=65535;previous=0;sink=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<64;++i)R16(0x5500+i*2)=0;
    R16(0x5600)=0;R16(0x57FE)=0xA55A;R16(0x5CFE)=0x5AA5;
    copy(0x5800,cpu_irq,(u16)(cpu_irq_end-cpu_irq));copy(0x5B00,work,(u16)(work_end-work));
    copy(0x5C00,initialise,(u16)(initialise_end-initialise));
    copy(0x5D00,deform,(u16)(deform_end-deform));
    copy(0x6000,deform_loop,(u16)(deform_loop_end-deform_loop));
    copy(0x6200,copy_a,(u16)(copy_a_end-copy_a));copy(0x6300,copy_b,(u16)(copy_b_end-copy_b));
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<8;++i){R16(0xA000+i*2)=0;R16(0xA010+i*2)=GLYPH[i];}
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=(i>=32)?1:0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8202)=0xFFF;R16(0x820A)=0xFF8;R16(0x8282)=0xFFF;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8020)=0;R8(0x8021)=0;R8(0x8118)=0x80;
    R8(0x24)=0;R8(0x29)=(u8)(R8(0x29)&0xFE);R8(0x22)=22;R8(0x23)=1;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R32(0x6FD4)=0x5800;R32(0x6FF4)=(u32)completed;
    R8(0x8000)=0xC0;
    __asm("ldb rb3,3");__asm("ldb rc3,2");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,0");__asm("ldb rc3,3");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,2");__asm("ldb rc3,7");__asm("ldb rw3,4");__asm("swi 1");
    text(0,"MUX");text(3,"POS");text(4,"304");text(6,"WRK");text(9,"IRQ");text(12,"END");text(15,"ERR");
    __asm(" db 0x06,0x00");seen=frames;
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;keys=R8(0x6F82);
            if((keys&0x10)&&!(previous&0x10))engine=(engine+1)%3;
            if((keys&0x40)&&!(previous&0x40))paused^=1;
            if((keys&0x20)&&!(previous&0x20))stress^=1;
            if((keys&0x01)&&!(previous&0x01))compact^=1;
            previous=keys;
        }
        ((void (*)(void))0x5B00)();++R32(0x5540);
        if(stress){sink=R16(0x8800);sink=R16(0xA010);}
    }
}
static void __interrupt vblank(void)
{
    u16 i,m=engine,p;
    R16(0x552E)=R8(0x8009);R8(0x6F)=0x4E;
    R8(0x20)=0x80;R8(0x7C)=0;R8(0x7D)=0;
    R16(0x5506)=R16(0x5504);R16(0x5504)=0;
    R16(0x5512)=R16(0x5510);R16(0x5510)=0;
    R16(0x5528)=remaining0();R16(0x552A)=remaining1();
    R32(0x5518)=R32(0x5540);R32(0x5540)=0;
    if(!paused)phase=(phase+1)&31;p=phase;
    R16(0x5500)=m;R16(0x5502)=p;R16(0x551C)=paused;R16(0x551E)=stress;
    R16(0x5538)=compact;
    if(installed!=m){
        for(i=0;i<64;++i){
            R16(0x8800+i*4)=(!m||i==0||i==32)?0x1801:0x1E01;
            if(m&&i!=0&&i!=32){R8(0x8802+i*4)=(i%16)?8:136;R8(0x8803+i*4)=(i%16)?0:8;}
        }
        if(m==0)text(1,"ABS");if(m==1)text(1,"ROT");if(m==2)text(1,"DMA");installed=m;
    }
    if(!m){
        R32(0x5530)=(u32)&INITIAL[p*64];((void (*)(void))0x5C00)();
        R32(0x5508)=(u32)&FULL[p*256];
    }else{
        R32(0x5534)=(u32)&RELX[p*64];((void (*)(void))(compact?0x6000:0x5D00))();
        R16(0x8802)=INITIAL[p*64];R16(0x8882)=INITIAL[p*64+32];
        R32(0x5508)=(u32)&ROOTS[p*8];
    }
    R32(0x550C)=0x8802;R32(0x5520)=(u32)&DMA_A[p*7];R32(0x5524)=(u32)&DMA_B[p*7];
    R8(0x22)=22;R8(0x23)=1;
    if(R16(0x57FE)!=0xA55A||R16(0x5CFE)!=0x5AA5)R16(0x5514)|=1;
    num(7,(u16)R32(0x5518));num(10,R16(0x5506));num(13,R16(0x5512));num(16,R16(0x5514));
    if(compact)text(18,"SM ");else text(18,"SPD");
    R16(0x5516)=++frames;R16(0x552C)=R8(0x8009);R8(0x20)=0x81;
}
static void __interrupt completed(void){R8(0x20)=0x80;++R16(0x5510);}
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
