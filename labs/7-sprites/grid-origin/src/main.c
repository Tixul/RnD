typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "data.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define CFG ((volatile u16 *)0x5400)
#define ST ((volatile u16 *)0x5500)
u16 maps[289],patterns[MAX_COMPOSITES*8],last_fragment[289];
u8 xpos[256],ypos[256],vx[256],vy[256];
u16 histogram[64],xs[8],ys[8];
u16 shape,count,gx,gy,predicted,composites,fragments,duplicates,errors;
volatile u16 vblanks;
u16 publications,tick,unsafe_uploads,copy_errors;
const u16 __far *atlas_source;
extern void fragment(void),clear(void),upload(void),geometry(void),move_objects(void),move_oam(void),upload_oam(void);
extern const u8 __far fragment_end[],clear_end[],upload_end[],geometry_end[],move_objects_end[],move_oam_end[],upload_oam_end[];
extern void choose_fast(void);
extern const u8 __far choose_fast_end[];
void choose_grid(void);
void choose_grid_end(void);
void render_c(void);
static void init_objects(void);
static void load_shape(void);
static void copy_code(u16 dst,const u8 __far *begin,u16 length,u16 cap);
static void power_check(void);
static void __interrupt vblank(void);

void main(void)
{
    u16 i,j,k,word,old_shape,old_count,old_scene,seen,begin,selected_end,render_end;
    u8 keys,prior;
    vblanks=0;publications=0;tick=0;unsafe_uploads=0;copy_errors=0;errors=0;
    shape=0;count=0;gx=0;gy=0;predicted=0;composites=0;fragments=0;duplicates=0;
    prior=0;CFG[0]=2;CFG[1]=32;CFG[2]=1;CFG[3]=0;CFG[4]=2;CFG[5]=1;CFG[6]=1;CFG[7]=1;
    for(i=0;i<21;++i) ST[i]=0;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8202)=0xF00;R16(0x8282)=0x0F0;R16(0x8302)=0x211;R16(0x8304)=0x322;
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    for(k=0;k<8;++k) for(j=0;j<8;++j) {
        word=0;for(i=0;i<8;++i) word=(u16)(word|((u16)(((i+j+k)&7)<2 ? 2 : 1)<<(2*(7-i))));
        R16(0xA000+BG_BASE*16+k*16+j*2)=word;
    }
    for(j=0;j<32;++j) for(i=0;i<32;++i) {
        R16(0x9000+(j*32+i)*2)=0;R16(0x9800+(j*32+i)*2)=(u16)(BG_BASE+((i/2+j/3)&7));
    }
    for(j=0;j<8;++j) R16(0xA000+HW_TILE*16+j*2)=(j==0 || j==7) ? 0x5555 : 0x4001;
    for(i=0;i<64;++i) {
        word=(u16)(((12+(i>>3)*16)<<8)|(16+(i&7)*16));
        R16(0x8800+i*4)=(u16)(0x1800|HW_TILE);R16(0x8802+i*4)=word;R8(0x8C00+i)=0;
        R16(0x5200+i*2)=word;R8(0x5280+i*2)=(i&1) ? 1 : 255;R8(0x5281+i*2)=(i&2) ? 1 : 255;
    }
    R8(0x8002)=16;R8(0x8003)=12;R8(0x8004)=128;R8(0x8005)=128;
    R8(0x8030)=0;R8(0x8032)=240;R8(0x8033)=244;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    copy_code(0x5800,(const u8 __far *)choose_fast,(u16)((u32)choose_fast_end-(u32)choose_fast),1024);
    copy_code(0x5C00,(const u8 __far *)fragment,(u16)((u32)fragment_end-(u32)fragment),1024);
    copy_code(0x6000,(const u8 __far *)move_oam,(u16)((u32)move_oam_end-(u32)move_oam),256);
    copy_code(0x6100,(const u8 __far *)move_objects,(u16)((u32)move_objects_end-(u32)move_objects),256);
    copy_code(0x6200,(const u8 __far *)upload_oam,(u16)((u32)upload_oam_end-(u32)upload_oam),256);
    copy_code(0x6300,(const u8 __far *)clear,(u16)((u32)clear_end-(u32)clear),256);
    copy_code(0x6400,(const u8 __far *)upload,(u16)((u32)upload_end-(u32)upload),512);
    copy_code(0x6600,(const u8 __far *)geometry,(u16)((u32)geometry_end-(u32)geometry),1024);
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00");old_shape=65535;old_count=65535;old_scene=65535;
    for(;;) {
        power_check();keys=R8(0x6F82);
        if((keys&16) && !(prior&16)) { CFG[0]=(u16)((CFG[0]+1)%3);CFG[1]=64; }
        if((keys&32) && !(prior&32)) CFG[4]=(u16)((CFG[4]+1)%3);
        if((keys&64) && !(prior&64)) CFG[3]^=1;
        if((keys&1) && !(prior&1)) CFG[2]=(u16)((CFG[2]+1)%3);
        if((keys&2) && !(prior&2)) CFG[2]=(u16)((CFG[2]+2)%3);
        if((keys&4) && !(prior&4)) { if(CFG[1]>=8) CFG[1]=(u16)(CFG[1]-8); }
        if((keys&8) && !(prior&8)) CFG[1]=(u16)(CFG[1]+8);
        prior=keys;
        i=CFG[0]==0 ? 224 : (CFG[0]==1 ? 176 : 64);
        if(!CFG[4] && CFG[0]!=0) i=56;
        if(CFG[1]>i) CFG[1]=i;
        if(CFG[0]!=old_shape || CFG[1]!=old_count || CFG[2]!=old_scene) {
            if(CFG[0]!=old_shape) load_shape();init_objects();
            old_shape=CFG[0];old_count=CFG[1];old_scene=CFG[2];
        }
        if(CFG[3]!=1) { if(CFG[3]==0) ((Kernel)0x6100)();if(CFG[6]) ((Kernel)0x6000)();tick=(u16)((tick+1)&255); }
        begin=R16(0x8008);((Kernel)0x5800)();selected_end=R16(0x8008);
        if(CFG[5]) ((Kernel)0x6600)();else render_c();render_end=R16(0x8008);
        seen=vblanks;while(vblanks==seen) power_check();ST[11]=R16(0x8008);
        ((Kernel)0x6400)();if(CFG[6] && CFG[3]!=1) ((Kernel)0x6200)();
        R8(0x8032)=(u8)(gx-16);R8(0x8033)=(u8)(gy-12);
        R8(0x8034)=(u8)(tick>>2);R8(0x8035)=0;
        ST[12]=R16(0x8008);if((ST[12]>>8)<152 || (ST[12]>>8)>=198) ++unsafe_uploads;
        ++publications;ST[0]=vblanks;ST[1]=publications;ST[2]=shape;ST[3]=count;
        ST[4]=gx;ST[5]=gy;ST[6]=predicted;ST[7]=fragments;ST[8]=composites;
        ST[9]=duplicates;ST[10]=errors;ST[13]=unsafe_uploads;ST[14]=CFG[4];ST[15]=CFG[5];
        ST[16]=begin;ST[17]=selected_end;ST[18]=render_end;ST[19]=copy_errors;ST[20]=tick;
    }
}

void choose_grid(void)
{
    u16 i,x,y,bx,by,f,best,cx,cy,limit;
    shape=(u16)(CFG[0]%3);count=CFG[1];
    i=shape==0 ? 224 : (shape==1 ? 176 : 64);if(!CFG[4] && shape!=0) i=56;
    if(count>i) count=i;
    atlas_source=ATLAS+(OFFSETS[shape]<<3);
    if(shape==0) { gx=0;gy=0;predicted=count;return; }
    limit=(u16)((count*(shape==2 ? 225 : 81))>>6);
    for(i=0;i<64;++i) histogram[i]=0;
    for(i=0;i<8;++i) { xs[i]=0;ys[i]=0; }
    for(i=0;i<count;++i) { x=(u16)(xpos[i]&7);y=(u16)(ypos[i]&7);++histogram[(y<<3)+x];++xs[x];++ys[y]; }
    best=65535;bx=0;by=0;
    for(y=0;y<8;++y) for(x=0;x<8;++x) {
        if(shape==2) { cx=(u16)((8-x)&7);cy=(u16)((8-y)&7);f=(u16)((count<<2)-(xs[cx]<<1)-(ys[cy]<<1)+histogram[(cy<<3)+cx]); }
        else { cx=(u16)((7-x)&7);cy=(u16)((7-y)&7);f=(u16)(count+xs[cx]+ys[cy]+histogram[(cy<<3)+cx]); }
        if(!CFG[4] && (x!=0 || y!=0)) continue;
        if(CFG[4]==2 && f<=limit) { gx=x;gy=y;predicted=f;return; }
        if(f<best || (f==best && x==gx && y==gy)) { best=f;bx=x;by=y; }
    }
    gx=bx;gy=by;predicted=best;
}
void choose_grid_end(void) { }

void render_c(void)
{
    u16 i,k,x,y,cell,phase,tile;
    composites=0;fragments=0;duplicates=0;((Kernel)0x6300)();
    for(i=0;i<count;++i) {
        x=(u16)xpos[i]+gx;y=(u16)ypos[i]+gy;cell=(u16)((y>>3)*17+(x>>3));
        phase=(u16)((shape<<8)+((((y&7)<<3)+(x&7))<<2));
        for(k=0;k<4;++k) {
            tile=LOOKUP[phase+k];if(tile) {
                ++fragments;R16(0x5610)=(u16)(cell+(k&1)+(k>>1)*17);R16(0x5612)=tile;((Kernel)0x5C00)();
            }
        }
    }
}
static void init_objects(void)
{
    u16 i,x,y,limit,mod;
    limit=CFG[0]==0 ? 127 : (CFG[0]==1 ? 126 : 120);mod=(u16)(limit+1);
    for(i=0;i<256;++i) {
        if(CFG[2]==1) { x=(u16)(((i&7)*16+3)%mod);y=(u16)((((i>>3)&7)*16+5)%mod); }
        else if(CFG[2]==2) { x=55;y=55; }
        else { x=(u16)((i*17+(i>>3)*3)%mod);y=(u16)((i*29+(i/7)*7)%mod); }
        xpos[i]=(u8)x;ypos[i]=(u8)y;vx[i]=(i&1) ? 1 : 255;vy[i]=(i&2) ? 1 : 255;
    }
}
static void load_shape(void)
{
    u16 i,seen,s;
    s=(u16)(CFG[0]%3);seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=0;
    for(i=0;i<COUNTS[s]*8;++i) { R16(0xA010+i*2)=ATLAS[(OFFSETS[s]<<3)+i];if((i&63)==0) power_check(); }
    seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=128;
}
static void copy_code(u16 dst,const u8 __far *begin,u16 length,u16 cap)
{
    u16 i;if(length==0 || length>cap) { ++copy_errors;return; }
    for(i=0;i<length;++i) R8(dst+i)=begin[i];
}
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
