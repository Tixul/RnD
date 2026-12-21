typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef u16 (*Kernel)(void);
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define R32(a) (*(volatile u32 *)(a))
#define tags ((volatile u16 *)0x5534)
#include "data.h"
#include "font.h"
extern u16 k0(void),k1(void),k2(void),k3(void),k4(void),k5(void),k6(void),k7(void);
extern const u8 __far k0_end[],k1_end[],k2_end[],k3_end[],k4_end[],k5_end[],k6_end[],k7_end[];
extern const u8 __far copy_code[],copy_code_end[],work[],work_end[];
extern void arm_bridge(void);
extern void publication(void);
extern u16 remaining0(void),remaining1(void);
static Kernel functions[8];
static const u8 __far *ends[8];
static u16 sizes[8],rounded[8];
static volatile u16 frames,engine,batch,pattern,loading,loading_slot,loading_id;
static volatile u16 requests,errors,misses,copies,done_count,executing;
static u16 ui_engine,ui_pattern;
static void __interrupt vblank(void);
static void __interrupt completed(void);
static void sync_load(u16 id,u16 slot);
static void dma_load(u16 id,u16 slot);
static void cancel(void);
static void text(u16 row,const char __far *s);
static void num(u16 cell,u16 n);

void main(void)
{
    u16 i,j,seen,keys,previous,id,next,slot,found,answer,phase;
    Kernel fn;
    frames=0;engine=1;batch=4;pattern=0;loading=0;loading_slot=0;loading_id=0;
    requests=0;errors=0;misses=0;copies=0;done_count=0;executing=65535;previous=0;
    ui_engine=65535;ui_pattern=65535;
    functions[0]=k0;functions[1]=k1;functions[2]=k2;functions[3]=k3;
    functions[4]=k4;functions[5]=k5;functions[6]=k6;functions[7]=k7;
    ends[0]=k0_end;ends[1]=k1_end;ends[2]=k2_end;ends[3]=k3_end;
    ends[4]=k4_end;ends[5]=k5_end;ends[6]=k6_end;ends[7]=k7_end;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<128;++i)R16(0x5500+i*2)=0;
    tags[0]=65535;tags[1]=65535;
    for(i=0;i<32;++i){R16(0x5600+i*2)=0;R16(0x5700+i*2)=0;}
    R16(0x567E)=0xA55A;R16(0x577E)=0x5AA5;
    for(i=0;i<128;++i)R8(0x5800+i)=0;
    R16(0x57FE)=0xA55A;R16(0x5880)=0x5AA5;
    for(i=0;i<8;++i){
        sizes[i]=(u16)((u32)ends[i]-(u32)functions[i]);rounded[i]=(sizes[i]+3)&65532;
        R16(0x5580+i*2)=sizes[i];R16(0x5590+i*2)=rounded[i];R32(0x55A0+i*4)=(u32)functions[i];
        if(!sizes[i]||rounded[i]>64)errors|=1;
    }
    for(i=0;i<(u16)(copy_code_end-copy_code);++i)R8(0x5A00+i)=copy_code[i];
    for(i=0;i<(u16)(work_end-work);++i)R8(0x5B00+i)=work[i];
    for(i=0;i<1024;++i){R16(0x9000+i*2)=0;R16(0x9800+i*2)=0;}
    for(i=0;i<8;++i)R16(0xA000+i*2)=0;
    for(i=0;i<sizeof(FONT);++i){R8(0xBC00+i)=FONT[i];if((i&63)==0)R8(0x6F)=0x4E;}
    for(i=0;i<128;++i)R16(0x8800+i*2)=0;
    for(i=0;i<64;++i)R8(0x8C00+i)=0;
    for(i=0;i<256;++i)R16(0x8200+i*2)=0;
    R16(0x8282)=0xFFF;R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8012)=0;R8(0x8118)=0x80;R8(0x24)=0;R8(0x29)=(u8)(R8(0x29)&0xFE);
    R8(0x22)=1;R8(0x23)=1;R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    R32(0x6FCC)=(u32)vblank;R32(0x6FF4)=(u32)completed;
    R8(0x8000)=0xC0;
    __asm("ldb rb3,0");__asm("ldb rc3,2");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,0");__asm("ldb rc3,3");__asm("ldb rw3,4");__asm("swi 1");
    __asm("ldb rb3,2");__asm("ldb rc3,7");__asm("ldb rw3,4");__asm("swi 1");
    text(2,"ERR     WORK       ");text(4,"MISS    COPY        ");
    text(6,"ID      REPEAT      ");text(8,"DMA0    DMA1        ");
    text(10,"RAM 128 + RELAY 4   ");
    text(15,"A ENGINE UP REPEAT ");text(17,"OPTION PREDICTION  ");
    __asm(" db 0x06,0x00");
    seen=frames;
    for(;;){
        if(R8(0x6F85)||(R8(0x6F82)&0x80)){
            __asm("ldb ra3,3");__asm("ldb rw3,0");__asm("swi 1");
        }
        if(seen!=frames){
            seen=frames;keys=R8(0x6F82);
            if((keys&0x10)&&!(previous&0x10)){cancel();engine=(engine+1)&3;tags[0]=65535;tags[1]=65535;}
            if((keys&0x01)&&!(previous&0x01)){batch=(batch==8)?1:batch*2;}
            if((keys&0x40)&&!(previous&0x40)){cancel();pattern^=1;tags[0]=65535;tags[1]=65535;}
            previous=keys;
            phase=seen&31;id=(seen-1)&7;next=seen&7;
            if(pattern)id=(id*5+phase/3)&7;
            if(errors&1)continue;
            for(i=0;i<32;++i)R16(0x5600+i*2)=INPUTS[phase*32+i];
            found=65535;slot=0;
            if(engine==1){
                if(tags[0]!=id)sync_load(id,0);
                found=0;
            }else if(engine>=2){
                for(i=0;i<2;++i)if(tags[i]==id && !(loading&&loading_slot==i))found=i;
            }
            fn=(found==65535)?functions[id]:(Kernel)(0x5800+found*64);
            if(engine>=2 && found==65535)++misses;
            executing=found;
            if(engine>=2 && !loading){
                slot=(found==0)?1:0;
                j=(engine==2)?next:id;
                if(tags[slot]!=j)dma_load(j,slot);
            }
            R16(0x5500)=engine;R16(0x5502)=batch;R16(0x5504)=pattern;
            R16(0x5506)=id;R16(0x5508)=phase;R16(0x550A)=found;
            for(i=0;i<batch;++i){answer=fn();if(answer!=EXPECTED[id*32+phase])errors|=2;}
            R16(0x550C)=answer;R16(0x550E)=EXPECTED[id*32+phase];
            executing=65535;++requests;
            if(R16(0x57FE)!=0xA55A||R16(0x5880)!=0x5AA5||R16(0x567E)!=0xA55A||R16(0x577E)!=0x5AA5)errors|=4;
            R16(0x5510)=requests;
            publication();
        }
        ((void (*)(void))0x5B00)();++R32(0x5540);
    }
}
static void sync_load(u16 id,u16 slot)
{
    tags[slot]=65535;
    R32(0x5550)=(u32)functions[id];R32(0x5554)=0x5800+slot*64;R16(0x5558)=rounded[id]/2;
    ((void (*)(void))0x5A00)();tags[slot]=id;++copies;
}
static void dma_load(u16 id,u16 slot)
{
    if(slot==executing){errors|=8;return;}
    tags[slot]=65535;loading_id=id;loading_slot=slot;loading=1;
    R32(0x5550)=(u32)functions[id];R32(0x5554)=0x5800+slot*64;R16(0x555A)=rounded[id]/4;
    R8(0x20)=0x80;R8(0x22)=1;R8(0x23)=1;arm_bridge();R8(0x20)=0x83;++copies;
}
static void cancel(void)
{
    __asm(" db 0x06,0x07");
    R8(0x20)=0x80;R8(0x7C)=0;R8(0x7D)=0;
    if(loading)tags[loading_slot]=65535;
    loading=0;
    __asm(" db 0x06,0x00");
}
static void __interrupt completed(void)
{
    R8(0x20)=0x80;
    if(loading){tags[loading_slot]=loading_id;loading=0;++done_count;}
}
static void __interrupt vblank(void)
{
    R16(0x5530)=R16(0x8008);
    R8(0x6F)=0x4E;
    R32(0x5514)=R32(0x5540);R32(0x5540)=0;
    R16(0x5518)=errors;R16(0x551A)=misses;R16(0x551C)=copies;R16(0x551E)=done_count;
    R16(0x5520)=loading;R16(0x5522)=remaining0();R16(0x5524)=remaining1();
    R16(0x5526)=tags[0];R16(0x5528)=tags[1];R16(0x552A)=executing;
    if(ui_engine!=engine){
        if(engine==0)text(0,"ROM DIRECT         ");
        else if(engine==1)text(0,"CPU OVERLAY        ");
        else if(engine==2)text(0,"DMA PREFETCH       ");
        else text(0,"DMA LATE           ");ui_engine=engine;
    }
    if(ui_pattern!=pattern){text(12,"PREDICTABLE         ");if(pattern)text(12,"PREDICTION MISSES    ");ui_pattern=pattern;}
    num(2*32+4,errors);num(2*32+13,(u16)R32(0x5514));
    num(4*32+5,misses);num(4*32+14,copies);
    num(6*32+3,R16(0x5506));num(6*32+14,batch);
    num(8*32+5,remaining0());num(8*32+14,remaining1());
    R16(0x552C)=++frames;
    R16(0x5532)=R16(0x8008);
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
