typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "data.h"
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define CFG ((volatile u16 *)0x5400)
#define ST ((volatile u16 *)0x5500)
volatile u16 vblanks;
u16 publications,tick,unsafe_uploads;
u16 oam_shadow[128];
u8 pal_shadow[64];
extern void upload_shadow(void);
extern const u8 __far upload_shadow_end[];
const signed char __far WAVE[32]={0,0,1,1,1,2,2,2,2,2,2,2,1,1,1,0,0,0,-1,-1,-1,-2,-2,-2,-2,-2,-2,-2,-1,-1,-1,0};
static void __interrupt vblank(void);
static void power_check(void);
static void load_scene(u16 s);
static void publish_page(u16 s,u16 page);
static void text(u16 cell,const char __far *s);
static void num3(u16 cell,u16 n);

void main(void)
{
    u16 i,j,seen,old_scene,old_page,s,page,n,x,y;
    u8 keys,prior;
    vblanks=0;publications=0;tick=0;unsafe_uploads=0;prior=0;
    CFG[0]=0;CFG[1]=0;CFG[2]=0;CFG[3]=1;
    for(i=0;i<16;++i) ST[i]=0;
    for(i=0;i<128;++i) oam_shadow[i]=0;
    for(i=0;i<64;++i) pal_shadow[i]=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8282)=0xFFF;R16(0x8302)=0x222;R16(0x8304)=0x333;
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    for(j=0;j<8;++j) R16(0xA000+BG_TILE*16+j*2)=j<4 ? 0x55AA : 0xAA55;
    for(i=0;i<sizeof(FONT);++i) R8(0xA000+FONT_BASE*16+i)=FONT[i];
    for(i=0;i<1024;++i) { R16(0x9000+i*2)=0;R16(0x9800+i*2)=BG_TILE; }
    for(i=0;i<64;++i) { R16(0x8800+i*4)=0;R16(0x8802+i*4)=0;R8(0x8C00+i)=0; }
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    n=(u16)((u32)upload_shadow_end-(u32)upload_shadow);
    for(i=0;i<n;++i) R8(0x5800+i)=((const u8 __far *)upload_shadow)[i];
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00");old_scene=65535;old_page=65535;
    for(;;) {
        power_check();keys=R8(0x6F82);
        if((keys&16) && !(prior&16)) { CFG[0]=(u16)((CFG[0]+1)%SCENE_COUNT);CFG[1]=0; }
        if((keys&32) && !(prior&32)) CFG[2]^=1;
        if((keys&1) && !(prior&1)) CFG[3]^=1;
        if((keys&8) && !(prior&8)) ++CFG[1];
        if((keys&4) && !(prior&4) && CFG[1]) --CFG[1];
        prior=keys;s=(u16)(CFG[0]%SCENE_COUNT);
        n=(u16)((ENTRY_COUNTS[s]+63)>>6);page=(u16)(CFG[1]%n);
        if(s!=old_scene) { load_scene(s);old_scene=s;old_page=65535; }
        if(page!=old_page) publish_page(s,page);
        if(!CFG[2]) tick=(u16)((tick+1)&255);
        for(i=0;i<64;++i) {
            x=(u16)(8+(i&7)*18+(int)WAVE[(tick+i*3)&31]);
            y=(u16)(24+(i>>3)*15+(int)WAVE[(tick*2+i*5)&31]);
            oam_shadow[i*2+1]=(u16)((y<<8)|x);
        }
        seen=vblanks;while(vblanks==seen) power_check();ST[8]=R16(0x8008);
        ((Kernel)0x5800)();
        if(page!=old_page) { num3(18*32+5,page);old_page=page; }
        ST[9]=R16(0x8008);
        if((ST[9]>>8)<152 || (ST[9]>>8)>=198) ++unsafe_uploads;
        ++publications;ST[0]=vblanks;ST[1]=publications;ST[2]=s;ST[3]=page;ST[4]=tick;
        ST[5]=PAL_COUNTS[s];ST[6]=TILE_COUNTS[s];ST[7]=STYLE_COUNTS[s];ST[10]=unsafe_uploads;
        if(CFG[3] && (publications&127)==0) CFG[1]=(u16)((page+1)%n);
    }
}
static void publish_page(u16 s,u16 page)
{
    u16 i,index,e;
    const u16 __far *entries;
    entries=ENTRY_PTRS[s];index=(u16)(page*64);
    for(i=0;i<64;++i) {
        if(index>=ENTRY_COUNTS[s]) index=0;e=entries[index++];
        oam_shadow[i*2]=(u16)((e&0xC1FF)|0x1800);pal_shadow[i]=(u8)((e>>9)&15);
    }
}
static void load_scene(u16 s)
{
    u16 i,seen;
    const u16 __far *tiles,*pals;
    tiles=TILE_PTRS[s];pals=PAL_PTRS[s];
    seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=0;
    for(i=0;i<TILE_COUNTS[s]*8;++i) { R16(0xA010+i*2)=tiles[i];if((i&63)==0) R8(0x6F)=0x4E; }
    for(i=0;i<64;++i) R16(0x8200+i*2)=i<PAL_COUNTS[s]*4 ? pals[i] : 0xD4D;
    for(i=0;i<40;++i) R16(0x9000+i*2)=0;
    text(0,NAMES[s]);text(32,"PAL     TILE");num3(32+4,PAL_COUNTS[s]);num3(32+12,TILE_COUNTS[s]);
    text(18*32,"PAGE      A SCENE");
    seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=160;
}
static void text(u16 cell,const char __far *s)
{
    while(*s) { R16(0x9000+cell*2)=(u16)(FONT_BASE+(u8)*s++-32);++cell; }
}
static void num3(u16 cell,u16 n)
{
    R16(0x9000+cell*2)=(u16)(FONT_BASE+16+(n/100)%10);
    R16(0x9000+cell*2+2)=(u16)(FONT_BASE+16+(n/10)%10);
    R16(0x9000+cell*2+4)=(u16)(FONT_BASE+16+n%10);
}
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
