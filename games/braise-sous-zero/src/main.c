/* BRAISE SOUS ZERO - independent, small game built from existing art banks. */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "data.h"
#include "font.h"
#define R8(a) (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
#define ST ((volatile u16 *)0x5500)
#define TITLE 0u
#define PLAY 1u
#define PAUSE 2u
#define CLEAR 3u
#define LOST 4u
#define WON 5u
#define PICKUPS 4u
#define ENEMIES 8u
#define TRAILS 8u
u16 oam_shadow[128],hud_shadow[40];
u8 pal_shadow[64];
volatile u16 vblanks;
u16 state,stage,lives,collected,score,best,remaining,energy,heat,invuln;
u16 dash,cooldown,wind,tick,ui_tick,publications,unsafe_uploads,errors,oam_count,map_dirty;
u16 player_x16,player_y16,facing,moving,spawn_cursor,transition,graze,peak_oam;
s16 last_dx,last_dy,dash_dx,dash_dy;
u8 pick_x[PICKUPS],pick_y[PICKUPS],enemy_x[ENEMIES],enemy_y[ENEMIES];
u8 trail_x[TRAILS],trail_y[TRAILS],trail_t[TRAILS];
u16 trail_cursor;
u16 sound_live,sound_timer,sound_period,sound_sequence;
extern void upload_frame(void),upload_map(void);
extern const u8 __far upload_frame_end[],upload_map_end[];
const u8 __far SPOT_X[16]={32,128,128,32,80,48,112,80,24,136,56,104,40,120,64,96};
const u8 __far SPOT_Y[16]={112,112,40,40,80,64,96,32,80,64,128,48,96,128,48,112};

static void power_check(void);
static void __interrupt vblank(void);
static void new_game(void);
static void begin_wave(void);
static void step_game(u8 keys,u8 pressed);
static void render(void);
static void build_hud(void);
static void place(u16 entry,s16 x,s16 y,u16 forced_pal);
static void hero(u16 pose,s16 x,s16 y,u16 mirror,u16 force);
static void pickup(u16 pose,s16 x,s16 y);
static void ember(u16 pose,s16 x,s16 y,u16 pal);
static void lettering(s16 x,s16 y,const char __far *text);
static void center(s16 y,const char __far *text);
static void number(s16 x,s16 y,u16 n);
static void spawn_pickup(u16 slot);
static void particles(u16 x,u16 y,u16 count);
static u16 field(u16 x,u16 y,u16 near);
static u16 distance(u16 a,u16 b);
static void copy_code(u16 dst,const u8 __far *src,u16 length,u16 cap);
static void sound(u16 period,u16 duration,u16 volume);

void main(void)
{
    u16 i,j,seen,old_stage;
    u8 keys,prior,pressed;
    vblanks=0;publications=0;unsafe_uploads=0;errors=0;best=0;ui_tick=0;peak_oam=0;
    prior=0;map_dirty=1;sound_live=0;sound_timer=0;sound_period=200;sound_sequence=0;
    for(i=0;i<128;++i) oam_shadow[i]=0;
    for(i=0;i<64;++i) pal_shadow[i]=0;
    for(i=0;i<40;++i) hud_shadow[i]=FONT_BASE+(15u<<9);
    for(i=0;i<24;++i) ST[i]=0;
    new_game();state=TITLE;old_stage=65535;
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    for(i=0;i<SPRITE_PALS*4;++i) R16(0x8200+i*2)=SPRITE_PALETTES[i];
    for(i=0;i<64;++i) R16(0x8300+i*2)=BG_PALETTES[i];
    R16(0x8282)=0xFC9;
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    for(i=0;i<STATIC_TILES*8;++i) { R16(0xA010+i*2)=TILES[i];if((i&63)==0) R8(0x6F)=0x4E; }
    for(i=0;i<sizeof(FONT);++i) { R8(0xA000+FONT_BASE*16+i)=FONT[i];if((i&127)==0) R8(0x6F)=0x4E; }
    for(i=0;i<1024;++i) { R16(0x9000+i*2)=0;R16(0x9800+i*2)=i<608 ? DECOR[i] : 0;if((i&127)==0) R8(0x6F)=0x4E; }
    for(i=0;i<64;++i) { R16(0x8800+i*4)=0;R16(0x8802+i*4)=0;R8(0x8C00+i)=0; }
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    copy_code(0x5800,(const u8 __far *)upload_frame,(u16)((u32)upload_frame_end-(u32)upload_frame),256);
    copy_code(0x5900,(const u8 __far *)upload_map,(u16)((u32)upload_map_end-(u32)upload_map),256);
    for(i=0;i<sizeof(SOUND_DRIVER);++i) R8(0x7000+i)=SOUND_DRIVER[i];
    for(i=0;i<5;++i) R8(0x7F00+i)=0;
    R16(0xB8)=0x5555;sound_live=1;
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0x80;
    __asm(" db 0x06, 0x00");
    for(;;) {
        power_check();keys=R8(0x6F82);pressed=(u8)(keys&~prior);prior=keys;
        ui_tick=(u16)((ui_tick+1)&255);
        if(sound_timer && --sound_timer==0) sound(sound_period,0,15);
        if(state==TITLE || state==LOST || state==WON) {
            if(pressed&16) new_game();
            else if(state==TITLE) wind=(u16)((wind+1)&255);
        } else if(state==PAUSE) {
            if(pressed&64) state=PLAY;
        } else if(state==CLEAR) {
            if(transition) --transition;
            if(!transition || (pressed&16)) { ++stage;begin_wave();state=PLAY; }
        } else if(pressed&64) { state=PAUSE;sound(sound_period,0,15); }
        else step_game(keys,pressed);
        if(score>best) best=score;
        render();build_hud();
        seen=vblanks;while(vblanks==seen) power_check();ST[21]=R16(0x8008);
        if(map_dirty || stage!=old_stage) {
            *(volatile u32 *)0x5600=(u32)(HAZARD_MAPS+stage*608);
            ((Kernel)0x5900)();map_dirty=0;old_stage=stage;
        }
        ((Kernel)0x5800)();R8(0x8032)=(u8)wind;
        R16(0x8282)=heat ? 0x2BF : (state==PLAY ? ((tick&16) ? 0xFC9 : 0xDB8) : 0x865);
        ST[22]=R16(0x8008);if((ST[22]>>8)<152 || (ST[22]>>8)>=198) ++unsafe_uploads;
        ++publications;
        ST[0]=state;ST[1]=stage;ST[2]=lives;ST[3]=collected;ST[4]=score;ST[5]=best;
        ST[6]=(u16)(player_x16>>4);ST[7]=(u16)(player_y16>>4);ST[8]=wind;ST[9]=remaining;
        ST[10]=dash;ST[11]=cooldown;ST[12]=energy;ST[13]=heat;ST[14]=invuln;
        ST[15]=oam_count;ST[16]=publications;ST[17]=vblanks;ST[18]=unsafe_uploads;ST[19]=errors;
        ST[20]=tick;ST[23]=peak_oam;
        for(i=0;i<PICKUPS;++i) R16(0x5580+i*2)=(u16)(((u16)pick_y[i]<<8)|pick_x[i]);
        for(i=0;i<ENEMIES;++i) R16(0x55A0+i*2)=(u16)(((u16)enemy_y[i]<<8)|enemy_x[i]);
    }
}

static void new_game(void)
{
    score=0;stage=0;lives=3;state=PLAY;begin_wave();sound(180,10,5);
}
static void begin_wave(void)
{
    u16 i;
    player_x16=80u<<4;player_y16=112u<<4;facing=0;moving=0;collected=0;remaining=2100;
    energy=6;heat=0;invuln=75;dash=0;cooldown=0;wind=0;tick=0;transition=0;graze=0;
    spawn_cursor=stage*3;last_dx=0;last_dy=-1;dash_dx=0;dash_dy=-1;trail_cursor=0;map_dirty=1;
    for(i=0;i<PICKUPS;++i) { pick_x[i]=SPOT_X[i];pick_y[i]=SPOT_Y[i]; }
    for(i=0;i<ENEMIES;++i) { enemy_x[i]=(i&1) ? 150 : 10;enemy_y[i]=(u8)(30+(i>>1)*28); }
    for(i=0;i<TRAILS;++i) { trail_x[i]=0;trail_y[i]=0;trail_t[i]=0; }
}
static u16 distance(u16 a,u16 b) { return a>b ? (u16)(a-b) : (u16)(b-a); }
static u16 field(u16 x,u16 y,u16 near)
{
    u16 wx,index,value;
    if(y<24 || y>=136) return 0;
    wx=(u16)((x+wind)&255);index=(u16)(stage*3584+((y-24)<<5)+(wx>>3));
    value=near ? (u16)NEAR_MASKS[index] : (u16)HIT_MASKS[index];
    return (u16)(value&(1u<<(wx&7)));
}
static void particles(u16 x,u16 y,u16 count)
{
    u16 i,n;
    for(i=0;i<count;++i) { n=trail_cursor;trail_cursor=(u16)((trail_cursor+1)&7);trail_x[n]=(u8)(x+(i&1)*4-2);trail_y[n]=(u8)y;trail_t[n]=(u8)(12+i*2); }
}
static void spawn_pickup(u16 slot)
{
    u16 attempt,index,i,ok,x,y;
    for(attempt=0;attempt<16;++attempt) {
        index=(u16)(spawn_cursor++&15);x=SPOT_X[index];y=SPOT_Y[index];
        ok=(u16)(distance(x,player_x16>>4)>14 || distance(y,player_y16>>4)>14);
        for(i=0;i<PICKUPS;++i) if(i!=slot && distance(x,pick_x[i])<16 && distance(y,pick_y[i])<16) ok=0;
        if(ok) break;
    }
    pick_x[slot]=(u8)x;pick_y[slot]=(u8)y;
}
static void step_game(u8 keys,u8 pressed)
{
    s16 dx,dy,speed,x,y;
    u16 i,px,py,hit,ex,ey,n;
    ++tick;if(remaining) --remaining;
    if(cooldown) --cooldown;if(invuln) --invuln;if(heat) --heat;
    for(i=0;i<TRAILS;++i) if(trail_t[i]) { --trail_t[i];if((tick&3)==0 && trail_y[i]>25) --trail_y[i]; }
    dx=0;dy=0;if(keys&4) dx=-1;if(keys&8) dx=1;if(keys&1) dy=-1;if(keys&2) dy=1;
    moving=(u16)(dx!=0 || dy!=0);
    if(moving) { last_dx=dx;last_dy=dy;if(dx) facing=(u16)(dx<0); }
    if((pressed&16) && !cooldown) { dash=10;cooldown=70;dash_dx=last_dx;dash_dy=last_dy;particles(player_x16>>4,player_y16>>4,2);sound(220,5,6); }
    if((pressed&32) && energy>=6) { energy=0;heat=90;cooldown=0;particles(player_x16>>4,player_y16>>4,6);sound(460,25,5); }
    if(dash) { dx=dash_dx;dy=dash_dy;speed=(dx && dy) ? 51 : 72;--dash;if((tick&1)==0) particles(player_x16>>4,player_y16>>4,1); }
    else speed=(dx && dy) ? 17 : 24;
    x=(s16)player_x16+dx*speed;y=(s16)player_y16+dy*speed;
    if(x<8*16) x=8*16;if(x>151*16) x=151*16;if(y<27*16) y=27*16;if(y>132*16) y=132*16;
    player_x16=(u16)x;player_y16=(u16)y;px=(u16)(x>>4);py=(u16)(y>>4);
    if(!heat) {
        if(stage==0) { if(tick&1) wind=(u16)((wind+1)&255); }
        else wind=(u16)((wind+1+((stage==2) && ((tick&3)==0)))&255);
    }
    n=(u16)(4+stage*2);hit=field(px,py,0);
    for(i=0;i<n;++i) {
        if(!heat && ((tick+i)&1)==0) {
            if(enemy_x[i]<px) ++enemy_x[i];else if(enemy_x[i]>px) --enemy_x[i];
            if(enemy_y[i]<py) ++enemy_y[i];else if(enemy_y[i]>py) --enemy_y[i];
        }
        ex=distance(px,enemy_x[i]);ey=distance(py,enemy_y[i]);
        if(ex<7 && ey<7 && ex*ex+ey*ey<36) hit=1;
    }
    if(hit && !invuln && !dash && !heat) { if(lives) --lives;invuln=90;particles(px,py,6);sound(420,12,4); }
    else if(!hit && !heat && field(px,py,1) && (tick&7)==0) {
        ++score;if(++graze>=8) { graze=0;if(energy<6) ++energy; }
    }
    for(i=0;i<PICKUPS;++i) if(distance(px,pick_x[i])<10 && distance(py,pick_y[i])<10) {
        score=(u16)(score+100);++collected;if(energy<6) ++energy;particles(pick_x[i],pick_y[i],5);spawn_pickup(i);sound((u16)(100-collected*7),8,3);break;
    }
    if(!lives || !remaining) { state=LOST;sound(650,30,5);return; }
    if(collected>=6) {
        score=(u16)(score+200+remaining/12);if(lives<3) ++lives;
        if(stage==2) { state=WON;sound(70,45,4); }else { state=CLEAR;transition=90;sound(110,18,4); }
    }
}

static void place(u16 entry,s16 x,s16 y,u16 forced_pal)
{
    u16 n;
    if(x<=-8 || x>=160 || y<=-8 || y>=152) return;
    if(oam_count>=64) { ++errors;return; }
    n=oam_count++;oam_shadow[n*2]=(u16)((entry&0xC1FF)|0x1800);
    oam_shadow[n*2+1]=(u16)(((u16)(u8)y<<8)|(u8)x);
    pal_shadow[n]=(u8)(forced_pal==255 ? ((entry>>9)&15) : forced_pal);
}
static void hero(u16 pose,s16 x,s16 y,u16 mirror,u16 force)
{
    u16 i,n,e;s16 dx;
    n=(u16)(HERO_START[pose]+HERO_COUNT[pose]);
    for(i=HERO_START[pose];i<n;++i) {
        dx=(s16)HERO_DX[i];e=HERO_PIECES[i];
        if(mirror) { dx=(s16)(-dx-8);e^=0x8000; }
        place(e,(s16)(x+dx),(s16)(y+(s16)HERO_DY[i]),force);
    }
}
static void pickup(u16 pose,s16 x,s16 y)
{
    u16 i,n;n=(u16)(PICKUP_START[pose]+PICKUP_COUNT[pose]);
    for(i=PICKUP_START[pose];i<n;++i) place(PICKUP_PIECES[i],(s16)(x+PICKUP_DX[i]),(s16)(y+PICKUP_DY[i]),255);
}
static void ember(u16 pose,s16 x,s16 y,u16 pal)
{
    u16 i;i=EMBER_START[pose];place(EMBER_PIECES[i],(s16)(x+EMBER_DX[i]),(s16)(y+EMBER_DY[i]),pal);
}
static void lettering(s16 x,s16 y,const char __far *text)
{
    while(*text) { if(*text!=' ') place((u16)(FONT_BASE+(u8)*text-32),x,y,PAL_WHITE);x+=8;++text; }
}
static void center(s16 y,const char __far *text)
{
    u16 n;const char __far *p;p=text;n=0;while(*p++) ++n;lettering((s16)(80-n*4),y,text);
}
static void number(s16 x,s16 y,u16 n)
{
    place((u16)(FONT_BASE+16+(n/1000)%10),x,y,PAL_WHITE);
    place((u16)(FONT_BASE+16+(n/100)%10),(s16)(x+8),y,PAL_WHITE);
    place((u16)(FONT_BASE+16+(n/10)%10),(s16)(x+16),y,PAL_WHITE);
    place((u16)(FONT_BASE+16+n%10),(s16)(x+24),y,PAL_WHITE);
}
static void render(void)
{
    u16 i,pose,force,n;
    oam_count=0;
    if(state==PLAY || state==PAUSE) {
        pose=dash ? (u16)(8+(tick>>1)%3) : (moving ? (u16)(4+((tick>>3)&3)) : (u16)((tick>>4)&3));
        if(invuln>78) pose=11;
        force=(invuln && (ui_tick&4)==0) ? PAL_WHITE : 255;
        hero(pose,(s16)(player_x16>>4),(s16)(player_y16>>4),facing,force);
        for(i=0;i<PICKUPS;++i) pickup((u16)(((ui_tick>>3)+i)&3),pick_x[i],pick_y[i]);
        n=(u16)(4+stage*2);
        for(i=0;i<n;++i) place(ENEMY_PIECES[0],(s16)(enemy_x[i]+ENEMY_DX[0]),(s16)(enemy_y[i]+ENEMY_DY[0]),heat ? PAL_BRIGHT : 255);
        for(i=0;i<TRAILS;++i) if(trail_t[i]) ember((u16)((trail_t[i]>>2)&3),trail_x[i],trail_y[i],trail_t[i]>8 ? PAL_BRIGHT : PAL_DIM);
        if(dash) place((u16)(FONT_BASE+'+'-32),(s16)((player_x16>>4)-4),(s16)((player_y16>>4)-4),PAL_WHITE);
        if(state==PAUSE) { center(64,"PAUSE");center(80,"OPTION REPRENDRE"); }
    } else if(state==TITLE) {
        center(30,"BRAISE");center(42,"SOUS ZERO");hero((u16)((ui_tick>>4)&3),80,62,0,255);
        center(78,"6 ECLATS PAR VAGUE");center(94,"A JOUER");center(114,"A DASH B CHALEUR");center(126,"FLECHES");
    } else if(state==CLEAR) {
        center(48,"VAGUE TERMINEE");center(68,"A CONTINUER");hero((u16)((ui_tick>>4)&3),80,102,0,255);
    } else {
        center(30,state==WON ? "VILLE SAUVEE !" : "BRAISE ETEINTE");
        center(50,"SCORE");number(64,62,score);center(80,"RECORD");number(64,92,best);center(114,"A REJOUER");
        hero((u16)((ui_tick>>4)&3),80,140,0,state==LOST ? PAL_DIM : 255);
    }
    if(oam_count>peak_oam) peak_oam=oam_count;
    for(i=oam_count;i<64;++i) { oam_shadow[i*2]=0;oam_shadow[i*2+1]=0;pal_shadow[i]=0; }
}
static void build_hud(void)
{
    u16 i,n;
    for(i=0;i<40;++i) hud_shadow[i]=(u16)(FONT_BASE+(15u<<9));
    if(state==TITLE) return;
    hud_shadow[0]=(u16)(FONT_BASE+'V'-32+(14u<<9));hud_shadow[1]=(u16)(FONT_BASE+16+lives+(15u<<9));
    hud_shadow[4]=(u16)(FONT_BASE+'S'-32+(14u<<9));
    hud_shadow[5]=(u16)(FONT_BASE+16+(score/1000)%10+(15u<<9));hud_shadow[6]=(u16)(FONT_BASE+16+(score/100)%10+(15u<<9));
    hud_shadow[7]=(u16)(FONT_BASE+16+(score/10)%10+(15u<<9));hud_shadow[8]=(u16)(FONT_BASE+16+score%10+(15u<<9));
    n=(u16)((remaining+59)/60);hud_shadow[11]=(u16)(FONT_BASE+'T'-32+(14u<<9));
    hud_shadow[12]=(u16)(FONT_BASE+16+(n/10)%10+(15u<<9));hud_shadow[13]=(u16)(FONT_BASE+16+n%10+(15u<<9));
    hud_shadow[17]=(u16)(FONT_BASE+16+stage+1+(15u<<9));hud_shadow[18]=(u16)(FONT_BASE+'/'-32+(15u<<9));hud_shadow[19]=(u16)(FONT_BASE+19+(15u<<9));
    hud_shadow[20]=(u16)(FONT_BASE+'E'-32+(14u<<9));hud_shadow[21]=(u16)(FONT_BASE+16+collected+(15u<<9));
    hud_shadow[22]=(u16)(FONT_BASE+'/'-32+(15u<<9));hud_shadow[23]=(u16)(FONT_BASE+22+(15u<<9));
    hud_shadow[26]=(u16)(FONT_BASE+'A'-32+(14u<<9));hud_shadow[27]=(u16)(FONT_BASE+(cooldown ? '-' : '+')-32+(15u<<9));
    hud_shadow[30]=(u16)(FONT_BASE+'B'-32+(14u<<9));hud_shadow[31]=(u16)(FONT_BASE+16+energy+(15u<<9));
    hud_shadow[32]=(u16)(FONT_BASE+'/'-32+(15u<<9));hud_shadow[33]=(u16)(FONT_BASE+22+(15u<<9));
}
static void copy_code(u16 dst,const u8 __far *src,u16 length,u16 cap)
{
    u16 i;if(!length || length>cap) { ++errors;return; }for(i=0;i<length;++i) R8(dst+i)=src[i];
}
static void sound(u16 period,u16 duration,u16 volume)
{
    if(!sound_live) return;
    sound_period=period;sound_timer=duration;
    R8(0x7F00)=(u8)(0x80|(period&15));R8(0x7F01)=(u8)((period>>4)&63);R8(0x7F02)=(u8)(0x90|volume);
    sound_sequence=(u16)((sound_sequence+1)&255);R8(0x7F04)=(u8)sound_sequence;
}
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
