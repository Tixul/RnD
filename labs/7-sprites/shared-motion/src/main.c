/* Shared motion is represented by GPU scroll; only local residuals deform tiles. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "data.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define CFG ((volatile u16 *)0x5400)
#define ST ((volatile u16 *)0x5500)
volatile u16 vblanks;
u16 tick,publications,unsafe_uploads,missed_vblanks;
u16 pending[8],previous_cells[8],scratch[64],residual_xy[4];
u8 offsets[4];
u16 geometry_dirty,last_geometry_tick,last_residual_mode;
const u16 __far *atlas_source,*map_source,*background_source;
static u16 selected;
extern void move_oam(void),upload_oam(void);
extern const u8 __far move_oam_end[],upload_oam_end[];
extern void publish_fast(void);
extern const u8 __far publish_fast_end[];
static void __interrupt vblank(void);
static void power_check(void);
static void load_scene(u16 which);
static void copy_code(u16 dst,const u8 __far *src,u16 length);
static void put_cell(u16 plane,u16 cell,u16 entry);
void prepare(void);
void prepare_end(void);
void publish(void);

void main(void)
{
    u16 i,j,seen,old_scene,old_priority,start,finish,before,oam_dirty;
    u8 keys,prior;
    vblanks=0;tick=0;publications=0;unsafe_uploads=0;missed_vblanks=0;
    old_priority=65535;prior=0;selected=0;
    geometry_dirty=1;last_geometry_tick=65535;last_residual_mode=65535;
    for(i=0;i<18;++i) ST[i]=0;
    CFG[0]=3;CFG[1]=1;CFG[2]=1;CFG[3]=1;CFG[4]=0;CFG[5]=0;CFG[6]=0;CFG[7]=1;CFG[8]=1;
    for(i=0;i<8;++i) { previous_cells[i]=65535;pending[i]=65535; }
    for(i=0;i<64;++i) scratch[i]=0;
    for(i=0;i<4;++i) { offsets[i]=0;residual_xy[i]=0; }
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    R16(0x8202)=0xF00;R16(0x8282)=0x0F0;R16(0x8302)=0x00F;
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    for(j=0;j<8;++j) R16(0xA000+HARDWARE_TILE*16+j*2)=(j==0 || j==7) ? 0x5555 : 0x4001;
    for(i=0;i<64;++i) {
        R16(0x8800+i*4)=(u16)(0x1800|HARDWARE_TILE);
        R16(0x8802+i*4)=(u16)(((12+(i>>3)*16)<<8)|(16+(i&7)*16));
        R8(0x8C00+i)=0;
        R8(0x4800+i*2)=(u8)((i&7)*16);R8(0x4801+i*2)=(u8)((i>>3)*16);
        R8(0x4900+i*2)=(i&1) ? 1 : 255;R8(0x4901+i*2)=(i&2) ? 1 : 255;
    }
    R8(0x8002)=16;R8(0x8003)=12;R8(0x8004)=128;R8(0x8005)=128;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    copy_code(0x6000,(const u8 __far *)move_oam,(u16)((u32)move_oam_end-(u32)move_oam));
    copy_code(0x6200,(const u8 __far *)upload_oam,(u16)((u32)upload_oam_end-(u32)upload_oam));
    copy_code(0x6400,(const u8 __far *)publish_fast,(u16)((u32)publish_fast_end-(u32)publish_fast));
    i=(u16)((u32)prepare_end-(u32)prepare);
    if(i>1024 || i==0) CFG[8]=0;
    else copy_code(0x6600,(const u8 __far *)prepare,i);
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00");old_scene=65535;
    for(;;) {
        power_check();keys=R8(0x6F82);
        if((keys&0x10) && !(prior&0x10)) CFG[0]=(u16)((CFG[0]+1)%4);
        if((keys&0x20) && !(prior&0x20)) CFG[1]^=1;
        if((keys&0x04) && !(prior&0x04)) CFG[2]=(u16)((CFG[2]+1)%3);
        if((keys&0x08) && !(prior&0x08)) CFG[3]^=1;
        if((keys&0x01) && !(prior&0x01)) CFG[5]^=1;
        if((keys&0x40) && !(prior&0x40)) CFG[4]^=1;
        prior=keys;
        if(CFG[0]!=old_scene) { load_scene((u16)(CFG[0]%4));old_scene=CFG[0]; }
        if(CFG[4]==2) tick=(u16)(CFG[6]&255);
        else if(CFG[4]==0) tick=(u16)((tick+1)&255);
        before=vblanks;start=R16(0x8008);
        if(CFG[8]) ((Kernel)0x6600)();else prepare();
        oam_dirty=(u16)(CFG[3] && CFG[4]==0);
        if(oam_dirty) ((Kernel)0x6000)();
        finish=R16(0x8008);
        if(vblanks!=before) ++missed_vblanks;
        seen=vblanks;while(vblanks==seen) power_check();
        ST[9]=R16(0x8008);
        if(CFG[7]) ((Kernel)0x6400)();else publish();
        if(oam_dirty) ((Kernel)0x6200)();
        if(CFG[5]!=old_priority) { R8(0x8030)=CFG[5] ? 0x80 : 0;old_priority=CFG[5]; }
        for(i=0;i<4;++i) R8(0x8032+i)=offsets[i];
        ++publications;
        ST[10]=R16(0x8008);
        if((ST[10]>>8)<152 || (ST[10]>>8)>=198) ++unsafe_uploads;
        ST[0]=vblanks;ST[1]=publications;ST[2]=tick;ST[3]=selected;
        ST[4]=CFG[1];ST[5]=CFG[2];ST[6]=CFG[4];ST[7]=start;ST[8]=finish;
        ST[11]=unsafe_uploads;ST[12]=missed_vblanks;ST[13]=ATLAS_COUNTS[selected];
        ST[14]=CFG[3];ST[15]=CFG[5];
        ST[16]=geometry_dirty;ST[17]=oam_dirty;
        for(i=0;i<4;++i) { R8(0x5540+i)=offsets[i];R16(0x5544+i*2)=residual_xy[i]; }
    }
}

void prepare(void)
{
    u16 i,p,k,x,y,cx,cy,cell,phase,at,local_tick,entry,row,word;
    const u16 __far *src,*fragment;
    at=(u16)(((CFG[1]&1)<<10)+(tick<<2));
    for(i=0;i<4;++i) offsets[i]=PATHS[at+i];
    local_tick=CFG[2]==1 ? tick : 0;
    if(last_geometry_tick==local_tick && last_residual_mode==CFG[2]) { geometry_dirty=0;return; }
    geometry_dirty=1;last_geometry_tick=local_tick;last_residual_mode=CFG[2];
    residual_xy[0]=(u16)((local_tick*3+5)&127);residual_xy[1]=(u16)((local_tick*5+9)&127);
    residual_xy[2]=(u16)((262-local_tick*5)&127);residual_xy[3]=(u16)((local_tick*3+21)&127);
    for(p=0;p<2;++p) {
        x=residual_xy[p*2];y=residual_xy[p*2+1];
        phase=(u16)((((y&7)<<3)+(x&7))<<5);
        for(k=0;k<4;++k) {
            at=(u16)(p*4+k);
            if(!CFG[2]) { pending[at]=65535;continue; }
            cx=(u16)(((x>>3)+(k&1))&15);cy=(u16)(((y>>3)+(k>>1))&15);
            cell=(u16)((cy<<4)+cx);pending[at]=cell;
            fragment=FRAGMENTS+phase+(k<<3);
#if RAW_BACKGROUND
            src=background_source+((p*256+cell)<<3);
            for(i=0;i<8;++i) scratch[(at<<3)+i]=(u16)(src[i]|fragment[i]);
#else
            entry=map_source[p*256+cell];
            if((entry&511)==0) {
                for(i=0;i<8;++i) scratch[(at<<3)+i]=fragment[i];
            } else {
                src=atlas_source+(((entry&511)-1)<<3);
                for(i=0;i<8;++i) {
                    row=(entry&0x4000) ? (u16)(7-i) : i;word=src[row];
                    if(entry&0x8000) word=(u16)(((u16)PAIR_REVERSE[(u8)word]<<8)|(u16)PAIR_REVERSE[(u8)(word>>8)]);
                    scratch[(at<<3)+i]=(u16)(word|fragment[i]);
                }
            }
#endif
        }
    }
}

/* Public boundary for verbatim relocation of this build's C function. The
 * verifier checks the copied bytes, all path ticks and actual execution PCs. */
void prepare_end(void) { }

/* A 128x128 torus is repeated into the hardware's 256x256 maps. The 128x128
 * viewport sees precisely one period; copies do not inflate the object count. */
static void put_cell(u16 plane,u16 cell,u16 entry)
{
    u16 addr;
    addr=(u16)(0x9000+(plane<<11)+((cell&15)<<1)+((cell>>4)<<6));
    R16(addr)=entry;R16(addr+32)=entry;R16(addr+1024)=entry;R16(addr+1056)=entry;
}

void publish(void)
{
    u16 i,p,k,cell;
    if(!geometry_dirty) return;
    /* Restore every old cell before inserting any new one, including overlap. */
    for(p=0;p<2;++p) for(k=0;k<4;++k) {
        i=(u16)(p*4+k);cell=previous_cells[i];
        if(cell!=65535) put_cell(p,cell,map_source[p*256+cell]);
    }
    for(i=0;i<64;++i) R16(0xA000+DYNAMIC_BASE*16+i*2)=scratch[i];
    for(p=0;p<2;++p) for(k=0;k<4;++k) {
        i=(u16)(p*4+k);cell=pending[i];
        if(cell!=65535) put_cell(p,cell,(u16)(DYNAMIC_BASE+i));
        previous_cells[i]=cell;
    }
}

static void load_scene(u16 which)
{
    u16 i,j,seen;
    selected=which;
    if(which==0) { atlas_source=ATLAS_0;map_source=MAPS_0; }
    else if(which==1) { atlas_source=ATLAS_1;map_source=MAPS_1; }
    else if(which==2) { atlas_source=ATLAS_2;map_source=MAPS_2; }
    else { atlas_source=ATLAS_3;map_source=MAPS_3; }
#if RAW_BACKGROUND
    if(which==0) background_source=BACK_0;
    else if(which==1) background_source=BACK_1;
    else if(which==2) background_source=BACK_2;
    else background_source=BACK_3;
#else
    background_source=0;
#endif
    /* Blank while rebuilding; transitions are explicitly excluded from cadence. */
    seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=0;
    for(i=0;i<ATLAS_COUNTS[which]*8;++i) {
        R16(0xA010+i*2)=atlas_source[i];if((i&63)==0) power_check();
    }
    for(i=0;i<2;++i) for(j=0;j<256;++j) {
        put_cell(i,j,map_source[i*256+j]);if((j&15)==0) power_check();
    }
    for(i=0;i<8;++i) previous_cells[i]=65535;
    last_geometry_tick=65535;last_residual_mode=65535;
    seen=vblanks;while(vblanks==seen) power_check();R8(0x8004)=128;
}

static void copy_code(u16 dst,const u8 __far *src,u16 length)
{
    u16 i;for(i=0;i<length;++i) R8(dst+i)=src[i];
}
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
