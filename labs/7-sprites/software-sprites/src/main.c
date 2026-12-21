/* Two background planes as a software-sprite engine. No mid-frame OAM writes.
 * Prevalidated atlas fragments, OR composition: all software objects monochrome.
 */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "atlas.h"
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define CFG ((volatile u16 *)0x5400)
#define ST ((volatile u16 *)0x5500)
#define OP ((volatile u32 *)0x5600)
u16 maps[512];
u16 patterns[MAX_COMPOSITES*8];
u16 last_fragment[256];
u8 xpos[256],ypos[256];
s8 vx[256],vy[256];
u16 composite_count,fragment_count,duplicate_count,bound_errors;
volatile u16 vblanks;
u16 publications;
static u16 shape,count,scene,ram_mode;
u16 duplicate_mode;
const u16 __far *atlas_source;
static Kernel renderer_ram;
extern void merge3(void),merge2(void),clear_maps(void),upload(void);
extern void fast_fragment(void),load_tiles(void);
extern void render_asm(void);
extern const u8 __far merge3_end[],merge2_end[],clear_maps_end[],upload_end[];
extern const u8 __far fast_fragment_end[],load_tiles_end[];
extern const u8 __far render_asm_end[];
extern void move_asm(void);
extern const u8 __far move_asm_end[];
static void __interrupt vblank(void);
static void power_check(void);
static void text(u16 cell,const char __far *s);
static void num3(u16 cell,u16 v);
static void init_objects(void);
static void step_objects(void);
static void copy_kernel(u16 dst,const u8 __far *begin,u16 length);
static void load_shape(void);

void add_fragment(u16 cell,u16 tile)
{
    u16 a,b,index;
    a=maps[256+cell];
    if(a==0) { maps[256+cell]=tile;last_fragment[cell]=tile;return; }
    if(duplicate_mode && last_fragment[cell]==tile) { ++duplicate_count;return; }
    last_fragment[cell]=tile;
    if(a>=COMP_BASE) {
        index=(u16)(a-COMP_BASE);
        OP[0]=(u32)(atlas_source+((tile-1)<<3));
        OP[3]=(u32)(patterns+(index<<3));
        if(ram_mode) ((Kernel)0x6200)();else merge2();
    } else if(maps[cell]==0) maps[cell]=tile;
    else {
        b=maps[cell];index=composite_count;
        if(index>=MAX_COMPOSITES) { ++bound_errors;return; }
        ++composite_count;maps[cell]=0;maps[256+cell]=(u16)(COMP_BASE+index);
        OP[0]=(u32)(atlas_source+((a-1)<<3));
        OP[1]=(u32)(atlas_source+((b-1)<<3));
        OP[2]=(u32)(atlas_source+((tile-1)<<3));
        OP[3]=(u32)(patterns+(index<<3));
        if(ram_mode) ((Kernel)0x6000)();else merge3();
    }
}

/* Public entry for the direct CPU timing probe as well as the live ROM. */
void render(void)
{
    u16 i,x,y,base,cell,tile,k,corner;
    shape=(u16)(CFG[0]%3);count=CFG[1];scene=(u16)(CFG[2]%3);
    if(shape==0) { if(count>256) count=256; } else if(count>64) count=64;
    ram_mode=CFG[4];duplicate_mode=CFG[5];
    atlas_source=PHASE_ATLAS+(SHAPE_OFFSETS[shape]<<3);
    composite_count=0;fragment_count=0;duplicate_count=0;
    if(ram_mode) ((Kernel)0x6300)();else clear_maps();
    for(i=0;i<count;++i) {
        x=(u16)xpos[i];y=(u16)ypos[i];cell=(u16)((y>>3)*16+(x>>3));
        base=(u16)(((y&7)<<3)|(x&7));
        if(shape==0) {
            tile=PHASE_LOOKUP[base<<2];++fragment_count;
            if(ram_mode) { R16(0x5610)=cell;R16(0x5612)=tile;((Kernel)0x5C00)(); }
            else add_fragment(cell,tile);
        } else {
            base=(u16)((shape<<8)+(base<<2));
            for(corner=0;corner<4;++corner) {
                tile=PHASE_LOOKUP[base+corner];
                if(tile) {
                    k=(u16)(cell+(corner&1)+((corner>>1)<<4));
                    ++fragment_count;
                    if(ram_mode) { R16(0x5610)=k;R16(0x5612)=tile;((Kernel)0x5C00)(); }
                    else add_fragment(k,tile);
                }
            }
        }
    }
}

void main(void)
{
    u16 i,j,seen,old_shape,old_count,old_scene,ras,upload_start;
    u8 keys,previous;
    vblanks=0;publications=0;bound_errors=0;previous=0;
    CFG[0]=2;CFG[1]=48;CFG[2]=0;CFG[3]=0;CFG[4]=1;CFG[5]=1;CFG[6]=1;
    for(i=0;i<16;++i) ST[i]=0;
    for(i=0;i<4;++i) OP[i]=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<1024;++i) { R16(0x9000+i*2)=0;R16(0x9800+i*2)=0; }
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    for(i=0;i<SHAPE_COUNTS[2]*8;++i) {
        R16(0xA010+i*2)=PHASE_ATLAS[(SHAPE_OFFSETS[2]<<3)+i];if((i&63)==0) R8(0x6F)=0x4E;
    }
    for(i=0;i<sizeof(FONT);++i) R8(0xA000+FONT_BASE*16+i)=FONT[i];
    for(j=0;j<8;++j) R16(0xA000+HW_TILE*16+j*2)=(j==0 || j==7) ? 0x5555 : 0x4001;
    for(i=0;i<64;++i) {
        R16(0x8800+i*4)=(u16)(0x1800|HW_TILE);
        R16(0x8802+i*4)=(u16)(((16+(i>>2)*8)<<8)|((i&3)*8));
        R8(0x8C00+i)=0;
    }
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8202)=0xF00;R16(0x8282)=0x0F0;R16(0x8302)=0x0F0;
    /* HUD uses palette1 (white) on SCR1; software fragments use palette0. */
    R16(0x828A)=0xFFF;
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    copy_kernel(0x6000,(const u8 __far *)merge3,(u16)((u32)merge3_end-(u32)merge3));
    copy_kernel(0x6200,(const u8 __far *)merge2,(u16)((u32)merge2_end-(u32)merge2));
    copy_kernel(0x6300,(const u8 __far *)clear_maps,(u16)((u32)clear_maps_end-(u32)clear_maps));
    copy_kernel(0x6400,(const u8 __far *)upload,(u16)((u32)upload_end-(u32)upload));
    i=(u16)((u32)fast_fragment_end-(u32)fast_fragment);
    if(i>1024) { ++bound_errors;CFG[4]=0; }else copy_kernel(0x5C00,(const u8 __far *)fast_fragment,i);
    copy_kernel(0x6500,(const u8 __far *)load_tiles,(u16)((u32)load_tiles_end-(u32)load_tiles));
    i=(u16)((u32)render_asm_end-(u32)render_asm);
    if(i>1024) { ++bound_errors;CFG[4]=0; }
    else copy_kernel(0x6600,(const u8 __far *)render_asm,i);
    renderer_ram=(Kernel)0x6600;
    i=(u16)((u32)move_asm_end-(u32)move_asm);
    if(i>256) { ++bound_errors;CFG[6]=0; }
    else copy_kernel(0x6100,(const u8 __far *)move_asm,i);
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0x80;
    text(0,"PHASE SPRITES");text(32,"H64 P    C");
    text(18*32,"A SIZE B OR OPTION");
    __asm(" db 0x06, 0x00");
    old_shape=65535;old_count=65535;old_scene=65535;
    for(;;) {
        power_check();keys=R8(0x6F82);
        if((keys&0x10) && !(previous&0x10)) {
            CFG[0]=(u16)((CFG[0]+1)%3);CFG[1]=CFG[0] ? 64 : 256;
        }
        if((keys&0x20) && !(previous&0x20)) CFG[5]^=1;
        if((keys&0x40) && !(previous&0x40)) CFG[3]^=1;
        if((keys&0x01) && !(previous&0x01)) CFG[2]=(u16)((CFG[2]+1)%3);
        if((keys&0x02) && !(previous&0x02)) CFG[2]=(u16)((CFG[2]+2)%3);
        if((keys&0x08) && !(previous&0x08)) {
            i=CFG[0]==0 ? 256 : 64;
            if(CFG[1]<i) CFG[1]=(u16)(CFG[1]+8);
            if(CFG[1]>i) CFG[1]=i;
        }
        if((keys&0x04) && !(previous&0x04)) {
            if(CFG[1]>=8) CFG[1]=(u16)(CFG[1]-8);else CFG[1]=0;
        }
        previous=keys;
        if(CFG[0]!=old_shape || CFG[1]!=old_count || CFG[2]!=old_scene) {
            if(CFG[0]!=old_shape) load_shape();
            init_objects();old_shape=CFG[0];old_count=CFG[1];old_scene=CFG[2];
        }
        if(!CFG[3] && CFG[2]==0) {
            if(CFG[6]) ((Kernel)0x6100)();else step_objects();
        }
        if(CFG[4]==1) renderer_ram();else render();ras=R16(0x8008);
        seen=vblanks;while(vblanks==seen) power_check();
        upload_start=R16(0x8008);
        if(CFG[4]) ((Kernel)0x6400)();else upload();
        ++publications;
        ST[0]=vblanks;ST[1]=publications;ST[2]=composite_count;ST[3]=fragment_count;
        ST[4]=duplicate_count;ST[5]=ras;ST[6]=upload_start;ST[7]=R16(0x8008);ST[8]=bound_errors;
        if((ST[7]>>8)<152 || (ST[7]>>8)>=198) ++ST[9];
        if((publications&31)==0 && R8(0x8009)<188 && R8(0x8009)>=152) {
            num3(32+5,CFG[1]);num3(32+11,composite_count);num3(32+16,CFG[2]);
        }
    }
}

static void copy_kernel(u16 dst,const u8 __far *src,u16 length)
{
    u16 i;for(i=0;i<length;++i) R8(dst+i)=src[i];
}
static void load_shape(void)
{
    u16 at,n,t,selected;
    selected=(u16)(CFG[0]%3);
    ((Kernel)0x6300)();composite_count=0;
    t=vblanks;while(vblanks==t) power_check();((Kernel)0x6400)();
    for(at=0;at<SHAPE_COUNTS[selected];at=(u16)(at+n)) {
        n=(u16)(SHAPE_COUNTS[selected]-at);if(n>64) n=64;
        OP[0]=(u32)(PHASE_ATLAS+((SHAPE_OFFSETS[selected]+at)<<3));
        OP[3]=(u32)(0xA010+(at<<4));R16(0x5618)=(u16)(n<<3);
        t=vblanks;while(vblanks==t) power_check();((Kernel)0x6500)();
    }
}
static void init_objects(void)
{
    u16 i,g,x,y,limit,mod;
    limit=CFG[0]==0 ? 127 : (CFG[0]==1 ? 126 : 120);mod=(u16)(limit+1);
    for(i=0;i<256;++i) {
        if(CFG[2]==1) { x=55;y=55; }
        else if(CFG[2]==2) { g=(u16)(i/3);x=(u16)((g%7)*16+7);y=(u16)((g/7)*16+7);x%=mod;y%=mod; }
        else { x=(u16)((i*17+(i>>3)*3)%mod);y=(u16)((i*29+(i/7)*7)%mod); }
        xpos[i]=(u8)x;ypos[i]=(u8)y;vx[i]=(i&1) ? 1 : -1;vy[i]=(i&2) ? 1 : -1;
    }
}
static void step_objects(void)
{
    u16 i,n,limit;s16 x,y;
    n=CFG[1];limit=CFG[0]==0 ? 127 : (CFG[0]==1 ? 126 : 120);
    if(CFG[0]==0) { if(n>256) n=256; } else if(n>64) n=64;
    for(i=0;i<n;++i) {
        x=(s16)xpos[i]+(s16)vx[i];y=(s16)ypos[i]+(s16)vy[i];
        if(x<0) { x=0;vx[i]=1; }if(x>(s16)limit) { x=(s16)limit;vx[i]=-1; }
        if(y<0) { y=0;vy[i]=1; }if(y>(s16)limit) { y=(s16)limit;vy[i]=-1; }
        xpos[i]=(u8)x;ypos[i]=(u8)y;
    }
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
    while(*s) { R16(0x9000+cell*2)=(u16)(FONT_BASE+(u8)*s++-32+0x200);++cell; }
}
static void num3(u16 cell,u16 v)
{
    R16(0x9000+cell*2)=(u16)(FONT_BASE+16+(v/100)%10+0x200);
    R16(0x9002+cell*2)=(u16)(FONT_BASE+16+(v/10)%10+0x200);
    R16(0x9004+cell*2)=(u16)(FONT_BASE+16+v%10+0x200);
}
