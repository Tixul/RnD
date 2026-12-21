/* BULLET PLANE - shmup bullets drawn in ONE scroll plane (SCR1).
 * SCR2 keeps a scrolling decor, the 64 hardware sprites stay free for actors.
 * No raster interrupt, no mid-frame OAM write: everything is sent at VBlank.
 * Art: StarGunner (decor, player ship, boss). */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "assets.h"
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))

/* Read by the RAM kernels (kernels.asm). */
u16 cellmap[32*19];                 /* SCR1 shadow, 32 cells per row */
u16 patterns[MAX_COMPOSITES*8];     /* OR-merged tiles built this frame */
u16 bul[NB*4];                      /* x[NB] y[NB] vx[NB] vy[NB], 8.8 ; y high byte 0 = free */
u16 lut[256];                       /* phase -> 4 atlas tiles, RAM copy */
u16 frag[ATLAS_COUNT*5];            /* per atlas tile: first row offset, 4 rows (RAM copy) */
u16 free_list[NB];                  /* addresses of free bullet slots, rebuilt by k_frame */
u32 freep;                          /* end of free_list */
u16 comp_count,alive,drops,loopn;   /* loopn: 1 while k_frame runs */
u8 paused;

volatile u16 vblanks;
u16 publications,fps,late,hits,kernel_errors;
u16 cap,pattern,tick,angle,ring,free_n,alive_est;
u16 ship_x,ship_y,boss_x,boss_y,boss_dir,inv,scroll;
u16 anim_wait,anim_frame,fan_wait,fan_step;
u16 comp_peak,alive_peak;           /* maxima, cleared by the test bench */
u16 line_a,line_b,line_c;           /* raster line before/after k_frame, end of game logic */

extern void k_merge(void),k_frame(void),k_upload(void);
extern const u8 __far k_merge_end[],k_frame_end[],k_upload_end[];
static void __interrupt vblank(void);
static void power_check(void);
static void text(u16 cell,const char __far *s);
static void num(u16 cell,u16 v,u16 digits);
static void load_words(u16 dst,const u16 __far *src,u16 n);
static void copy_kernel(u16 dst,const u8 __far *src,u16 length,u16 room);
static void spawn(u16 dir,u16 speed);
static void emit(void);
static u16 pixel_at(u16 px,u16 py);

void main(void)
{
    u16 i,seen,mark,pubmark,tile,w,p;
    u8 keys,previous;
    /* The console does not clear RAM: zero every static and the kernel area. */
    for(i=0x4000;i<0x6000;i+=2) R16(i)=0;
    previous=0;mark=0;pubmark=0;
    cap=64;ship_x=16;ship_y=68;boss_x=112;boss_y=60;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<1024;++i) { R16(0x9000+i*2)=0;R16(0x9800+i*2)=0; }
    R8(0x6F)=0x4E;
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    load_words(0xA010,ATLAS,ATLAS_COUNT*8);
    for(i=0;i<sizeof(FONT);++i) R8(0xA000+FONT_BASE*16+i)=FONT[i];
    R8(0x6F)=0x4E;
    load_words(0xA000+BG_BASE*16,BG_TILE_DATA,BG_TILES*8);
    load_words(0xA000+SHIP_BASE*16,SHIP_TILE_DATA,96);
    load_words(0xA000+BOSS_BASE*16,BOSS_TILE_DATA,96);
    load_words(0x9800,BG_MAP,32*19);
    for(i=0;i<256;++i) lut[i]=LUT_ROM[i];
    /* bit 15 of the first tile: this phase touches more than one cell */
    for(i=0;i<256;i+=4) if(lut[i+1] || lut[i+2] || lut[i+3]) lut[i]|=0x8000;
    freep=(u32)free_list;
    for(i=0;i<ATLAS_COUNT*5;++i) frag[i]=FRAG_ROM[i];
    for(i=0;i<64;++i) { R16(0x8800+i*4)=0;R16(0x8802+i*4)=0;R8(0x8C00+i)=0; }
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    for(i=0;i<4;++i) {
        R16(0x8200+i*2)=SHIP_PAL[i];R16(0x8208+i*2)=BOSS_PAL[i];
        R16(0x8210+i*2)=0xFFF;                  /* hit flash */
        R16(0x8300+i*2)=BG_PAL[i];
    }
    /* SCR1 palette 0 = bullets (rim, core, overlap), palette 1 = HUD text. */
    R16(0x8282)=0x02F;R16(0x8284)=0xBFF;R16(0x8286)=0xBFF;R16(0x828A)=0xFFF;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    copy_kernel(K_MERGE,(const u8 __far *)k_merge,(u16)((u32)k_merge_end-(u32)k_merge),K_FRAME-K_MERGE);
    copy_kernel(K_FRAME,(const u8 __far *)k_frame,(u16)((u32)k_frame_end-(u32)k_frame),K_UPLOAD-K_FRAME);
    copy_kernel(K_UPLOAD,(const u8 __far *)k_upload,(u16)((u32)k_upload_end-(u32)k_upload),0x100);
    text(0,"N    C    F   H   L ");
    for(i=0;i<12;++i) { R16(0x8810+i*4)=(u16)(0x1000|(BOSS_BASE+i));R8(0x8C04+i)=1; }
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0xC0;
    __asm(" db 0x06, 0x00");
    for(;;) {
        power_check();keys=R8(0x6F82);
        if((keys&0x10) && !(previous&0x10)) { cap=(u16)(cap+32);if(cap>NB) cap=32; }
        if((keys&0x20) && !(previous&0x20)) paused^=1;
        if((keys&0x40) && !(previous&0x40)) { ++pattern;if(pattern==3) pattern=0; }
        previous=keys;
        if((keys&0x01) && ship_y>=10) ship_y=(u16)(ship_y-2);
        if((keys&0x02) && ship_y<=134) ship_y=(u16)(ship_y+2);
        if((keys&0x04) && ship_x>=2) ship_x=(u16)(ship_x-2);
        if((keys&0x08) && ship_x<=142) ship_x=(u16)(ship_x+2);
        if(!paused && !kernel_errors) {
            ++tick;++scroll;
            if(++anim_wait==6) { anim_wait=0;if(++anim_frame==3) anim_frame=0; }
            if(boss_dir) { --boss_y;if(boss_y<=28) boss_dir=0; }
            else { ++boss_y;if(boss_y>=92) boss_dir=1; }
            emit();
        }
        line_a=R8(0x8009);
        if(!kernel_errors) ((Kernel)K_FRAME)();
        line_b=R8(0x8009);
        alive=(u16)(NB-((freep-(u32)free_list)>>1));
        if(comp_count>comp_peak) comp_peak=comp_count;
        if(alive>alive_peak) alive_peak=alive;
        if(inv) --inv;
        else if(pixel_at((u16)(ship_x+7),(u16)(ship_y+7)) || pixel_at((u16)(ship_x+8),(u16)(ship_y+7)) ||
                pixel_at((u16)(ship_x+7),(u16)(ship_y+8)) || pixel_at((u16)(ship_x+8),(u16)(ship_y+8))) {
            ++hits;inv=30;
        }
        line_c=R8(0x8009);
        seen=vblanks;while(vblanks==seen) power_check();
        /* ---- VBlank: every video write of the frame happens here ---- */
        if(!kernel_errors) ((Kernel)K_UPLOAD)();
        R8(0x8034)=(u8)(scroll>>1);
        /* No division or multiplication here: C runs from the cartridge and is slow. */
        tile=(u16)((0x1000|SHIP_BASE)+(anim_frame<<2));w=(u16)((ship_y<<8)|ship_x);
        R16(0x8800)=tile;R16(0x8804)=(u16)(tile+1);R16(0x8808)=(u16)(tile+2);R16(0x880C)=(u16)(tile+3);
        R16(0x8802)=w;R16(0x8806)=(u16)(w+8);R16(0x880A)=(u16)(w+0x800);R16(0x880E)=(u16)(w+0x808);
        tile=(u16)((inv&4) ? 0x0202 : 0);R16(0x8C00)=tile;R16(0x8C02)=tile;
        w=(u16)((boss_y<<8)|boss_x);
        for(p=0x8812;p<0x8842;p+=12) { R16(p)=w;R16(p+4)=(u16)(w+8);R16(p+8)=(u16)(w+16);w=(u16)(w+0x800); }
        ++publications;
        if((u16)(vblanks-mark)>=60) { fps=(u16)(publications-pubmark);mark=vblanks;pubmark=publications; }
        switch(publications&7) {
        case 0: num(1,alive,3);break;
        case 1: num(6,comp_count,3);break;
        case 2: num(11,fps,2);break;
        case 3: num(15,hits,2);break;
        case 4: num(19,(u16)(late+drops+kernel_errors>9 ? 9 : late+drops+kernel_errors),1);break;
        }
        if(R8(0x8009)<152) ++late;
    }
}

static void emit(void)
{
    u16 k;
    alive_est=alive;free_n=(u16)((freep-(u32)free_list)>>1);
    if(pattern==0) {                    /* two-arm spiral */
        spawn(angle,0);
        if(tick&1) spawn((u16)(angle+32),1);
        angle=(u16)(angle+3);
    } else if(pattern==1) {             /* rings: 16 bullets born on the same pixel */
        if((tick&15)==0) {
            for(k=0;k<16;++k) spawn((u16)(ring+k*4),(u16)(ring&1));
            ++ring;
        }
    } else {                            /* sweeping fan towards the player side */
        if(++fan_wait==6) {
            fan_wait=0;fan_step=(u16)((fan_step+1)&15);
            k=fan_step;if(k>8) k=(u16)(16-k);
            spawn((u16)(24+k),0);spawn((u16)(28+k),1);spawn((u16)(32+k),0);
            spawn((u16)(36+k),1);spawn((u16)(40+k),0);
        }
    }
}

static void spawn(u16 dir,u16 speed)
{
    u16 i;
    const u16 __far *d;
    if(alive_est>=cap || free_n==0) return;
    --free_n;i=(u16)((free_list[free_n]-(u16)(u32)bul)>>1);
    d=DIRS+(((speed<<6)+(dir&63))<<1);
    bul[i]=(u16)((boss_x+10)<<8);bul[NB+i]=(u16)((boss_y+14)<<8);
    bul[2*NB+i]=d[0];bul[3*NB+i]=d[1];
    ++alive_est;
}

/* Pixel-exact hit test straight from the bullet plane: no loop over bullets. */
static u16 pixel_at(u16 px,u16 py)
{
    u16 c,w;
    c=cellmap[((py>>3)<<5)+(px>>3)];
    if(c==0) return 0;
    if(c<COMP_BASE) w=ATLAS[((c-1)<<3)+(py&7)];
    else w=patterns[((c-COMP_BASE)<<3)+(py&7)];
    return (u16)((w>>((7-(px&7))<<1))&3);
}

static void load_words(u16 dst,const u16 __far *src,u16 n)
{
    u16 i;
    for(i=0;i<n;++i) { R16(dst+i*2)=src[i];if((i&63)==0) R8(0x6F)=0x4E; }
}
static void copy_kernel(u16 dst,const u8 __far *src,u16 length,u16 room)
{
    u16 i;
    if(length>room) { ++kernel_errors;return; }
    for(i=0;i<length;++i) R8(dst+i)=src[i];
}
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
static void text(u16 cell,const char __far *s)
{
    u16 c;      /* 16-bit on purpose: cc900 would add the bytes in 8 bits */
    while(*s) { c=(u16)(u8)*s++;R16(0x9000+cell*2)=(u16)(c+FONT_BASE-32+0x200);++cell; }
}
static void num(u16 cell,u16 v,u16 digits)
{
    while(digits) {
        --digits;
        R16(0x9000+(cell+digits)*2)=(u16)(FONT_BASE+16+v%10+0x200);
        v=(u16)(v/10);
    }
}
