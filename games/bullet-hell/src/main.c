/* ==========================================================================
 * BULLET HELL - NIVEAU 1
 * Le niveau 1 de StarGunner rejoue en bullet-hell sur Neo Geo Pocket Color.
 * Documentation complete : README.md.
 *
 * IDEE CENTRALE
 *   Les tirs ENNEMIS ne sont pas des sprites. Ils sont dessines dans le plan
 *   de defilement SCR1 (technique du labo ../bullet_plane) :
 *     - chaque tir 4x4 est pose dans la carte du plan avec des tuiles
 *       "pre-decalees" (une tuile par decalage possible dans une case 8x8) ;
 *     - si deux tirs tombent dans la meme case, une tuile "fusionnee" est
 *       fabriquee en RAM (OU logique des pixels) ;
 *     - carte + tuiles fusionnees sont envoyees en RAM video pendant le VBlank.
 *   Ce travail est fait par 3 petits programmes assembleur ("noyaux") copies
 *   en RAM au demarrage (src/kernels.asm, genere par generate.py).
 *   Le plan SCR2 garde le decor qui defile. Les 64 sprites materiels restent
 *   TOUS disponibles pour le jeu : vaisseau, options, tirs du joueur,
 *   ennemis, asteroides, boss, explosions, medailles, trainee du reacteur.
 *
 * CADENCE FIXE 30 IMAGES/S
 *   Le jeu avance d'un "pas" toutes les 2 images (2 VBlank), toujours.
 *   Toutes les vitesses sont doublees et toutes les minuteries divisees par
 *   deux par rapport a une version 60 images/s : le jeu garde sa vitesse.
 *   UNITE DE TEMPS DE CE FICHIER = 1 PAS = 1/30 s (sauf mention contraire).
 *
 * ORDRE D'UN PAS (boucle de main)
 *   1. manette -> logique du jeu (C, depuis la cartouche)  : game_logic()
 *   2. noyau K_FRAME : deplace les tirs ennemis, redessine la carte du plan
 *   3. textes du centre (STAGE 1, WARNING...), test de touche du vaisseau
 *   4. table des sprites construite en RAM                  : build_oam()
 *   5. attente du VBlank prevu (1 sur 2)
 *   6. VBlank : noyau K_UPLOAD (sprites + tuiles fusionnees + carte), decor,
 *      flash de bombe, un morceau du bandeau
 *   Aucune ecriture video n'a lieu pendant l'affichage.
 *
 * Graphismes : StarGunner (GraphX), non modifies. Code : C Toshiba cc900.
 * Attention cc900 : les calculs en u8 restent en 8 bits ; ce fichier
 * travaille donc presque partout en u16/s16 et caste explicitement.
 * ========================================================================== */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef void (*Kernel)(void);
#include "assets.h"     /* genere par generate.py : tuiles, tables, adresses */
#include "font.h"       /* genere par tools/make_font.py : police 5x7 */
#define R8(a) (*(volatile u8 *)(a))     /* acces direct a un registre/octet */
#define R16(a) (*(volatile u16 *)(a))   /* acces direct a un mot de 16 bits */

/* ---- Variables LUES/ECRITES PAR LES NOYAUX ASSEMBLEUR (kernels.asm) -------
 * Leurs noms sont importes par l'assembleur : ne pas les renommer sans
 * modifier generate.py. */
u16 cellmap[32*19];                 /* copie RAM de la carte du plan SCR1 :
                                     * 32 cases par ligne (largeur materielle),
                                     * 20 visibles ; lignes 1..17 = tirs */
u16 patterns[MAX_COMPOSITES*8];     /* tuiles fusionnees de ce pas (8 mots chacune) */
u16 bul[NB*4];                      /* tirs ennemis, 4 tableaux a la suite :
                                     * x[NB] y[NB] vx[NB] vy[NB] en virgule fixe 8.8
                                     * (octet haut = pixel). y = 0 : emplacement libre */
u16 lut[256];                       /* phase (dy*8+dx) -> 4 tuiles d'atlas (case,
                                     * case droite, case dessous, case diagonale) ;
                                     * bit 15 du 1er mot = le tir deborde sur
                                     * d'autres cases. Copie RAM de LUT_ROM. */
u16 frag[ATLAS_COUNT*5];            /* par tuile d'atlas : decalage de la 1re ligne
                                     * non vide, puis ses 4 lignes (copie RAM) */
u16 free_list[NB];                  /* adresses des emplacements de tirs libres,
                                     * reconstruite a chaque pas par K_FRAME */
u32 freep;                          /* fin de free_list (pointeur) */
u16 comp_count,alive,drops,loopn;   /* tuiles fusionnees du pas ; tirs vivants ;
                                     * fragments perdus (plus de place) ; 1 pendant K_FRAME */
u8 paused;                          /* 1 = K_FRAME redessine sans deplacer (banc) */
u16 oam[128];                       /* copie RAM de la table des sprites 0x8800 :
                                     * par sprite, mot 0 = tuile + attributs,
                                     * mot 1 = (y<<8)|x */
u16 oampal[32];                     /* copie RAM de 0x8C00 : 1 octet de palette
                                     * par sprite (declare en mots pour ldirw) */

/* ---- Tailles des reserves d'objets ---- */
#define NE 20                       /* ennemis */
#define NS 20                       /* tirs du joueur (sprites) */
#define NA 4                        /* asteroides */
#define NX 24                       /* sprites d'explosion (gerbes de 4) */
#define NM 12                       /* medailles */
#define NT (NE+NA+1)                /* cibles des tirs du joueur (+1 = boss) */
#define PRIO 0x1000u                /* attribut sprite : priorite 10 = ENTRE les
                                     * deux plans. Les tirs ennemis (SCR1, devant)
                                     * restent visibles par-dessus les sprites. */
#define BOSS_HP 600u                /* points de vie du boss (1 tir = 1) */

/* ---- Mesures et banc d'essai ---- */
volatile u16 vblanks;               /* compte les VBlank (interruption) */
u16 publications,fps,late,kernel_errors,slow;
                                    /* publications = images envoyees ;
                                     * fps = publications sur 60 VBlank (30 attendu) ;
                                     * late = envoi video fini HORS VBlank (doit rester 0) ;
                                     * kernel_errors = noyau trop gros pour sa place ;
                                     * slow = pas trop longs (une image sautee chacun) */
u16 cap,tick,free_n,alive_est,scroll,scroll_step,rng;
                                    /* cap = plafond de tirs ennemis vivants ;
                                     * tick = numero du pas ;
                                     * free_n/alive_est = places libres / tirs prevus,
                                     * tenus a jour par spawn() pendant le pas ;
                                     * scroll = decor en demi-pixels ; rng = hasard */
u16 comp_peak,alive_peak,spr_used,spr_prev,spr_peak,spr_over;
                                    /* maximums vus ; sprites utilises ce pas et le
                                     * precedent ; sprites refuses (au-dela de 64) */
u16 line_a,line_b,line_c,line_peak; /* ligne de balayage a des points du pas */
u16 deaths,bomb_count,kills,demo;   /* compteurs ; demo != 0 : le banc pilote le
                                     * vaisseau (valeur = touches) */
u16 prof[10];                       /* ligne de balayage aux points PROF(n), lue par
                                     * le banc pour savoir ou part le temps */
#define PROF(n) prof[n]=R8(0x8009)  /* 0x8009 = ligne en cours d'affichage (0..198) */

/* ---- Joueur ---- */
s16 ship_x,ship_y;                  /* coin haut-gauche du vaisseau 16x16 (pixels) */
u16 inv,dead_t,lives,bombs,score,fire_t,flash_t,anim_t,anim_f,focus;
                                    /* inv = invincibilite restante (pas) ;
                                     * dead_t = pas avant reapparition ;
                                     * score en DIZAINES (affiche avec un 0 de plus) ;
                                     * fire_t = attente avant la salve suivante ;
                                     * flash_t = flash blanc de la bombe ;
                                     * anim_t/anim_f = animation du vaisseau (3 poses) ;
                                     * focus = B maintenu (mode precis) */
s16 hist_x[32],hist_y[32];          /* trajet recent du vaisseau (anneau de 32) :
                                     * les 2 options suivent ce trajet */
u16 hist_i;                         /* derniere entree ecrite dans hist_x/hist_y */
u16 state,state_t;                  /* 0 = en jeu, 1 = game over, 2 = niveau fini ;
                                     * state_t = pas depuis le changement d'etat */

/* ---- Objets (tableaux paralleles, un indice = un objet) ---- */
s16 sx[NS],sy[NS]; u16 son[NS];     /* tirs du joueur : position, actif */
s16 ex[NE],ey[NE],evx[NE],ebase[NE],edir[NE],epx[NE],epy[NE];
                                    /* ennemis : ex/ey en 1/16 de pixel ; evx vitesse ;
                                     * ebase = ligne de base (sinus) ; edir = sens ;
                                     * epx/epy = position en pixels (calculee) */
u16 etype[NE],ehp[NE],et[NE],ephase[NE],efire[NE],eflash[NE];
                                    /* type 1..3 (0 = libre) ; vie ; age ; phase du
                                     * mouvement ; attente avant tir ; flash touche */
u16 nenemies;                       /* ennemis vivants */
s16 ax[NA],ay[NA],avx[NA],aw[NA],ah[NA]; u16 atype[NA],ahp[NA],aflash[NA];
                                    /* asteroides : pixels, vitesse, taille, type, vie */
s16 xx[NX],xy[NX]; u16 xt[NX];      /* explosions : position, age 1..6 (0 = libre) */
s16 mx_[NM],my_[NM]; u16 mt[NM];    /* medailles : position, type 1..3 (0 = libre) */
u16 medals;                         /* medailles ramassees */
s16 tx0[NT],tx1[NT],ty0[NT],ty1[NT]; u16 tid[NT],tn;
                                    /* liste compacte des cibles du pas (boites) ;
                                     * tid : <0x100 ennemi, 0x100+i asteroide, 0x200 boss */
u16 wv_type[2],wv_left[2],wv_int[2],wv_t[2],wv_y[2],wv_idx[2];
                                    /* 2 lanceurs d'escadrille en parallele : type,
                                     * restants, intervalle (pas), attente, ligne, rang */
u16 st_idx,st_wait,st_end;          /* lecteur du script : evenement, attente, fini */
u16 boss_on,boss_state,boss_hp,boss_t,boss_flash,angle,ring,fan_wait,fan_step,warn_t,escort_t;
                                    /* boss_state 0 = entree, 1 = combat, 2 = mort ;
                                     * angle/ring/fan_* = etat des motifs de tirs ;
                                     * warn_t = duree du WARNING ; escort_t = escorte */
s16 boss_x,boss_y,boss_dir;         /* position du boss 24x32, sens vertical */
const char __far *msg; u16 msg_t,msg_blink;
                                    /* message du centre, duree (0xFFFF = toujours),
                                     * clignotant ou non */
const char __far *msg2;             /* 2e ligne ("PRESS A") en fin de partie */

/* Noyaux : leur code est assemble dans la ROM, puis COPIE en RAM au
 * demarrage (K_MERGE/K_FRAME/K_UPLOAD = adresses RAM). On les appelle a
 * l'adresse RAM : la RAM est plus rapide que la cartouche. */
extern void k_merge(void),k_frame(void),k_upload(void);
extern const u8 __far k_merge_end[],k_frame_end[],k_upload_end[];
static void __interrupt vblank(void);
static void power_check(void);
static void text(u16 cell,const char __far *s);
static void num(u16 cell,u16 v,u16 digits);
static void load_words(u16 dst,const u16 __far *src,u16 n);
static void copy_kernel(u16 dst,const u8 __far *src,u16 length,u16 room);
static void spawn(s16 x,s16 y,u16 dir,u16 speed);
static u16 pixel_at(u16 px,u16 py);
static void init_game(void);
static void game_logic(u8 keys,u8 pressed);
static void build_oam(void);
static void overlay(void);
void kill_player(void);

/* ==========================================================================
 * SCRIPT DU NIVEAU
 * Repris de StarGunner (src/game/shmup.c, tableau s_stage1) : meme ordre,
 * memes vagues, memes asteroides. Escadrilles plus grosses (8..14 au lieu
 * de 5..8) et elles tirent toutes. Les Y ont deja +8 (bandeau du haut).
 * Un evenement = 6 nombres : { attente APRES l'evenement (pas), commande, a, b, c, d }
 *   WAVE  : a = type d'ennemi 1..3, b = nombre, c = intervalle (images),
 *           d = ligne centrale (pixels)
 *   WAIT  : attend qu'il reste au plus a ennemis et plus aucune escadrille
 *   AST   : a = type d'asteroide 1..5, b = y, c = vitesse x (pixels/image)
 *   SPEED : decor ralenti (avant le boss)
 *   0     : fin du script -> WARNING puis boss quand l'ecran est vide
 * S(s) = s secondes de StarGunner (vitesse de defilement 2) en pas de 30/s.
 * ========================================================================== */
#define S(s) ((s)*15)
#define WAVE 1
#define WAIT 2
#define AST 3
#define SPEED 4
static const s16 __far STAGE[] = {
    /* Acte 1 : intro, alternance haut / bas / centre */
    S(5),WAVE,1,12,8,40,  S(6),WAVE,2,12,6,112, S(5),WAVE,1,12,8,80,
    S(6),WAVE,2,13,6,56,  S(5),WAVE,1,13,8,120,
    /* Acte 2 : pression, premiers asteroides */
    S(4),WAVE,2,14,6,64,  S(2),AST,3,104,-2,0,  S(3),WAVE,1,14,8,48,
    S(3),WAVE,2,14,6,112, S(4),WAVE,3,10,6,80,
    0,AST,1,36,-3,0,      S(1),AST,4,116,-2,0,  S(3),WAVE,1,14,8,96,
    S(3),WAVE,2,14,6,48,  S(4),WAVE,3,10,6,104, 0,WAIT,0,0,0,0,
    /* champ d'asteroides */
    S(3),AST,1,24,-2,0,   S(1),AST,4,120,-3,0,  S(1),AST,5,64,-2,0,
    S(2),AST,3,96,-3,0,   S(1),AST,2,40,-2,0,   S(1),AST,1,124,-3,0,
    S(2),AST,4,80,-2,0,
    /* Acte 3 : respiration */
    S(5),WAVE,1,12,8,56,  S(5),WAVE,2,13,6,112, S(5),WAVE,1,12,8,80,
    /* Acte 4 : pression maximale */
    S(3),WAVE,2,14,6,72,  S(3),WAVE,1,14,6,40,  0,AST,2,48,-2,0,
    S(1),AST,5,104,-3,0,  S(3),WAVE,3,12,6,96,  S(3),WAVE,2,14,6,120,
    S(3),WAVE,1,14,6,32,  0,AST,1,40,-2,0,      S(1),AST,3,80,-3,0,
    S(1),AST,4,120,-2,0,  S(4),WAVE,3,12,6,64,  0,WAIT,0,0,0,0,
    S(3),AST,2,32,-2,0,   S(1),AST,5,104,-3,0,  S(1),AST,4,128,-2,0,
    S(1),AST,1,52,-3,0,   S(1),AST,3,84,-2,0,   S(1),AST,2,20,-3,0,
    S(1),AST,5,116,-2,0,  S(2),AST,4,68,-3,0,
    /* Avant le boss : decor ralenti */
    0,SPEED,1,0,0,0,      S(5),WAVE,2,13,6,80,  S(2),AST,2,64,-2,0,
    S(4),WAVE,1,12,8,56,  S(5),WAVE,3,12,6,104,
    0,0,0,0,0,0
};

/* ==========================================================================
 * DEMARRAGE puis BOUCLE PRINCIPALE (un tour = un pas = 2 VBlank)
 * ========================================================================== */
void main(void)
{
    u16 i,mark,pubmark,v,next;
    u8 keys,previous,pressed;
    /* La console NE met PAS la RAM a zero : on efface toutes les variables
     * (4000..5FFF) et la zone des noyaux (6000..67FF). La pile est sous 6C00. */
    for(i=0x4000;i<0x6800;i+=2) R16(i)=0;
    previous=0;mark=0;pubmark=0;rng=0xACE1;
    /* Coupe les minuteries et le DMA du processeur, mot de garde de la manette. */
    R8(0x20)=0x80;R8(0x73)=0;R8(0x74)=0;R8(0x79)=0;R8(0x7A)=0;
    R8(0x7C)=0;R8(0x7D)=0;R8(0x7E)=0;R8(0x7F)=0;R16(0xB8)=0xAAAA;
    /* Efface les cartes des plans SCR1 (0x9000) et SCR2 (0x9800). */
    for(i=0;i<1024;++i) { R16(0x9000+i*2)=0;R16(0x9800+i*2)=0; }
    R8(0x6F)=0x4E;                                  /* chien de garde */
    /* Tuiles (RAM video 0xA000, 16 octets par tuile) :
     *   0 = vide ; 1..113 = atlas des tirs ; 114..209 = fusions (remplies a
     *   chaque pas) ; 210..273 = police ; 274..319 = decor ; 320..366 = sprites */
    for(i=0;i<8;++i) R16(0xA000+i*2)=0;
    load_words(0xA010,ATLAS,ATLAS_COUNT*8);
    for(i=0;i<sizeof(FONT);++i) R8(0xA000+FONT_BASE*16+i)=FONT[i];
    R8(0x6F)=0x4E;
    load_words(0xA000+BG_BASE*16,BG_TILE_DATA,BG_TILES*8);
    load_words(0xA000+SPR_BASE*16,SPR_TILE_DATA,SPR_TILES*8);
    load_words(0x9800,BG_MAP,32*19);                /* decor dans SCR2 */
    /* Tables des noyaux copiees en RAM (lecture rapide). */
    for(i=0;i<256;++i) lut[i]=LUT_ROM[i];
    /* bit 15 du 1er mot : ce decalage touche aussi d'autres cases */
    for(i=0;i<256;i+=4) if(lut[i+1] || lut[i+2] || lut[i+3]) lut[i]|=0x8000;
    freep=(u32)free_list;
    for(i=0;i<ATLAS_COUNT*5;++i) frag[i]=FRAG_ROM[i];
    /* Sprites masques, palettes a zero puis chargees :
     *   0x8200 = 16 palettes sprites (14 utilisees, voir generate.py),
     *   0x8280 = palettes SCR1, 0x8300 = palettes SCR2 (decor). */
    for(i=0;i<64;++i) { R16(0x8800+i*4)=0;R16(0x8802+i*4)=0;R8(0x8C00+i)=0; }
    for(i=0;i<256;++i) R16(0x8200+i*2)=0;
    for(i=0;i<56;++i) R16(0x8200+i*2)=SPR_PAL[i];
    for(i=0;i<4;++i) R16(0x8300+i*2)=BG_PAL[i];
    /* SCR1 palette 0 = tirs (bord rouge-orange, coeur clair, chevauchement =
     * coeur), palette 1 = texte du bandeau. Couleur = 0x0BGR. */
    R16(0x8282)=0x02F;R16(0x8284)=0xBFF;R16(0x8286)=0xBFF;R16(0x828A)=0xFFF;
    /* Fenetre plein ecran 160x152 ; SCR1 devant SCR2 ; defilements a 0 ;
     * couleur de fond active. */
    R8(0x8002)=0;R8(0x8003)=0;R8(0x8004)=160;R8(0x8005)=152;
    R8(0x8030)=0;R8(0x8032)=0;R8(0x8033)=0;R8(0x8034)=0;R8(0x8035)=0;
    R8(0x8020)=0;R8(0x8021)=0;R8(0x8012)=0;R8(0x8118)=0x80;
    R8(0x6F86)=(u8)(R8(0x6F86)&0x9F);
    /* Copie des 3 noyaux en RAM ; s'ils ne tiennent pas dans leur place,
     * kernel_errors > 0 et le jeu ne les appelle jamais (L s'affiche). */
    copy_kernel(K_MERGE,(const u8 __far *)k_merge,(u16)((u32)k_merge_end-(u32)k_merge),K_FRAME-K_MERGE);
    copy_kernel(K_FRAME,(const u8 __far *)k_frame,(u16)((u32)k_frame_end-(u32)k_frame),K_UPLOAD-K_FRAME);
    copy_kernel(K_UPLOAD,(const u8 __far *)k_upload,(u16)((u32)k_upload_end-(u32)k_upload),0x100);
    /* Bandeaux fixes : ligne 0 (haut) et ligne 18 (bas, case 576 = 18*32). */
    text(0,"000000 V3 B3        ");
    text(576,"N000 S00 F00 C00 L0 ");
    init_game();
    /* Interruption VBlank (vecteur utilisateur 0x6FCC), ecran allume, puis
     * "ei 0" (octets 06 00) : les interruptions sont autorisees. */
    *(volatile u32 *)0x6FCC=(u32)vblank;R8(0x8000)=0xC0;
    __asm(" db 0x06, 0x00");
    next=(u16)(vblanks+2);                          /* VBlank de publication prevu */
    for(;;) {
        /* --- 1. manette (0x6F82 : bit0 haut, 1 bas, 2 gauche, 3 droite,
         *        4 A, 5 B, 6 OPTION) ; "pressed" = touches qui viennent
         *        d'etre enfoncees. La manette est lue une fois par pas :
         *        un appui de moins de 2 images peut etre manque. --- */
        power_check();keys=R8(0x6F82);
        if(demo) keys=(u8)demo;
        pressed=(u8)(keys&~previous);previous=keys;
        if(!kernel_errors) {
            ++tick;
            /* places libres = celles listees par le K_FRAME precedent */
            alive_est=alive;free_n=(u16)((freep-(u32)free_list)>>1);
            PROF(0);game_logic(keys,pressed);
        }
        /* --- 2. noyau K_FRAME : deplace les tirs, efface et redessine la
         *        carte RAM du plan, fabrique les fusions. --- */
        line_a=R8(0x8009);
        if(!kernel_errors) ((Kernel)K_FRAME)();
        line_b=R8(0x8009);
        alive=(u16)(NB-((freep-(u32)free_list)>>1));
        if(comp_count>comp_peak) comp_peak=comp_count;
        if(alive>alive_peak) alive_peak=alive;
        /* --- 3. textes du centre, poses APRES K_FRAME (qui efface la carte) --- */
        PROF(5);overlay();
        /* Touche du vaisseau : au pixel pres, lue DANS le plan des tirs
         * (coeur 2x2 au centre du vaisseau). Aucune boucle sur les tirs. */
        if(state==0 && !dead_t && !inv &&
           (pixel_at((u16)(ship_x+7),(u16)(ship_y+7)) || pixel_at((u16)(ship_x+8),(u16)(ship_y+7)) ||
            pixel_at((u16)(ship_x+7),(u16)(ship_y+8)) || pixel_at((u16)(ship_x+8),(u16)(ship_y+8))))
            kill_player();
        /* --- 4. table des sprites en RAM --- */
        PROF(6);build_oam();PROF(7);
        line_c=R8(0x8009);
        /* --- 5. cadence fixe : on publie un VBlank sur deux. Le VBlank occupe
         *    les lignes 152..198 ; l'envoi video en prend ~35 au pire. Si on
         *    arrive apres la ligne 158 (ou deja dans l'image suivante), l'envoi
         *    ne tiendrait plus : on attend le VBlank suivant (une image sautee,
         *    comptee dans slow) plutot que d'ecrire pendant l'affichage. --- */
        while((s16)(vblanks-next)<0) power_check();
        v=R8(0x8009);
        if(v<152 || v>158) {                /* trop tard : VBlank suivant */
            ++slow;next=vblanks;while(vblanks==next) power_check();
        }
        next=(u16)(vblanks+2);
        /* --- 6. VBlank : TOUTES les ecritures video du pas sont ici --- */
        if(!kernel_errors) ((Kernel)K_UPLOAD)();   /* sprites, fusions, carte */
        R8(0x8034)=(u8)(scroll>>1);                 /* defilement X du decor SCR2 */
        if(flash_t) {                               /* flash de bombe : palette du
                                                     * decor en blanc, puis rendue */
            --flash_t;
            for(i=0;i<4;++i) R16(0x8300+i*2)=(u16)(flash_t ? 0xFFF : BG_PAL[i]);
        }
        ++publications;
        if((u16)(vblanks-mark)>=60) { fps=(u16)(publications-pubmark);mark=vblanks;pubmark=publications; }
        /* Bandeau : un seul morceau par pas (les divisions de num() coutent). */
        switch(publications&7) {
        case 0: num(0,score,5);break;
        case 1: num(8,lives,1);num(11,bombs,1);break;
        case 2:
            if(boss_on) { text(14,"BOSS");num(18,(u16)(boss_hp/10),2); }
            else text(14,"      ");
            break;
        case 3: num(577,alive,3);break;             /* N : tirs ennemis */
        case 4: num(582,spr_used,2);break;          /* S : sprites */
        case 5: num(586,fps,2);break;               /* F : images/s */
        case 6: num(590,(u16)(comp_count>99 ? 99 : comp_count),2);break;   /* C */
        case 7: v=(u16)(late+drops+kernel_errors);num(594,(u16)(v>9 ? 9 : v),1);break;  /* L */
        }
        /* Si on est deja revenu dans l'affichage, l'envoi a deborde : defaut. */
        if(R8(0x8009)<152) ++late;
        PROF(8);
    }
}

/* ==========================================================================
 * OUTILS
 * ========================================================================== */
/* Hasard : registre a decalage 16 bits (explosions du boss, medailles). */
static u16 rnd(void)
{
    rng=(u16)((rng>>1)^((rng&1) ? 0xB400u : 0u));
    return rng;
}

/* Efface tous les tirs ennemis (bombe, mort, boss vaincu) : y = 0 = libre.
 * Ils rejoindront la liste libre au prochain K_FRAME ; d'ici la, plus aucun
 * tir ne peut naitre (alive_est = NB). */
static void kill_bullets(void)
{
    u16 i;
    for(i=0;i<NB;++i) bul[NB+i]=0;
    alive_est=NB;                   /* rien de plus ce pas */
}

/* Une explosion 8x8 (3 poses, 6 pas). Ignoree si la reserve est pleine. */
static void add_expl(s16 x,s16 y)
{
    u16 i;
    for(i=0;i<NX;++i) if(!xt[i]) { xx[i]=x;xy[i]=y;xt[i]=1;return; }
}

/* Gerbe de 4 explosions autour d'un point (4 sprites). */
static void burst(s16 x,s16 y)
{
    add_expl((s16)(x-4),(s16)(y-4));add_expl((s16)(x+4),(s16)(y-4));
    add_expl((s16)(x-4),(s16)(y+4));add_expl((s16)(x+4),(s16)(y+4));
}

/* Medaille lachee par un ennemi (type 1..3 = graphisme drop1..drop3). */
static void drop_medal(s16 x,s16 y,u16 type)
{
    u16 i;
    for(i=0;i<NM;++i) if(!mt[i]) { mx_[i]=x;my_[i]=y;mt[i]=type;return; }
}

/* Medailles : partent avec le decor, sont attirees par le vaisseau a moins
 * de 40 px, ramassees a moins de 10 px (50 points). */
static void medals_update(void)
{
    u16 i;
    s16 dx,dy;
    for(i=0;i<NM;++i) {
        if(!mt[i]) continue;
        mx_[i]=(s16)(mx_[i]-2);
        if(mx_[i]<-8) { mt[i]=0;continue; }
        if(dead_t || state) continue;
        dx=(s16)(ship_x+4-mx_[i]);dy=(s16)(ship_y+4-my_[i]);
        if(dx>-10 && dx<10 && dy>-10 && dy<10) { mt[i]=0;score=(u16)(score+5);++medals;continue; }
        if(dx>-40 && dx<40 && dy>-40 && dy<40) {
            mx_[i]=(s16)(mx_[i]+(dx>0 ? 4 : -2));my_[i]=(s16)(my_[i]+(dy>0 ? 3 : -3));
        }
    }
}

/* Message du centre : texte, duree en pas (0xFFFF = permanent), clignotant. */
static void show(const char __far *m,u16 t,u16 blink)
{
    msg=m;msg_t=t;msg_blink=blink;
}

/* Remise a zero d'une partie (demarrage et "PRESS A"). */
static void init_game(void)
{
    u16 i;
    kill_bullets();
    for(i=0;i<NE;++i) etype[i]=0;
    for(i=0;i<NA;++i) atype[i]=0;
    for(i=0;i<NS;++i) son[i]=0;
    for(i=0;i<NX;++i) xt[i]=0;
    for(i=0;i<NM;++i) mt[i]=0;
    wv_left[0]=wv_left[1]=0;nenemies=0;
    ship_x=16;ship_y=68;inv=60;dead_t=0;lives=3;bombs=3;score=0;fire_t=0;
    for(i=0;i<32;++i) { hist_x[i]=ship_x;hist_y[i]=ship_y; }
    /* script attend 2 s ; decor a 2 px par pas (1 px/image) ; 88 tirs max */
    state=0;state_t=0;st_idx=0;st_wait=60;st_end=0;scroll_step=4;
    boss_on=0;boss_state=0;warn_t=0;cap=88;
    msg2=0;show("STAGE 1",75,0);
}

/* Le vaisseau est touche : explosion, tirs effaces (repit), une vie de moins.
 * Plus de vie : GAME OVER. */
void kill_player(void)
{
    add_expl(ship_x,ship_y);add_expl((s16)(ship_x+8),ship_y);
    add_expl(ship_x,(s16)(ship_y+8));add_expl((s16)(ship_x+8),(s16)(ship_y+8));
    ++deaths;kill_bullets();
    if(lives) --lives;
    dead_t=30;
    if(!lives) { state=1;state_t=0;show("GAME OVER",0xFFFF,0);msg2="PRESS A"; }
}

/* ==========================================================================
 * NAISSANCE DES TIRS ENNEMIS
 * Une direction = 0..63 (64 directions, 0 = vers la droite, 16 = vers le bas,
 * 32 = vers la gauche). Une vitesse = 0..3, voir DIRS dans generate.py :
 *   0 = 2 px/pas, 1 = 1,25 (lent), 2 = 3 (rapide), 3 = 1,625.
 * ========================================================================== */
/* Direction 0..63 de (x,y) vers le coeur du vaisseau. Table ATAN_TAB de
 * 41x41 indexee par l'ecart divise par 8 (pas de calcul d'angle a l'execution). */
static u16 aim(s16 x,s16 y)
{
    s16 dx,dy;
    dx=(s16)(((s16)(ship_x+6-x)+160)>>3);
    dy=(s16)(((s16)(ship_y+6-y)+160)>>3);
    if(dx<0) dx=0;
    if(dx>40) dx=40;
    if(dy<0) dy=0;
    if(dy>40) dy=40;
    return ATAN_TAB[dy*41+dx];
}

/* Eventail de n tirs centre sur dir, espaces de step. */
static void fan(s16 x,s16 y,u16 dir,u16 n,u16 step,u16 speed)
{
    u16 k;
    dir=(u16)(dir-((n>>1)*step));
    for(k=0;k<n;++k) { spawn(x,y,dir,speed);dir=(u16)(dir+step); }
}

/* Anneau de n tirs (n divise 64), decale de off. */
static void ring_of(s16 x,s16 y,u16 n,u16 off,u16 speed)
{
    u16 k,step;
    step=(u16)(64/n);
    for(k=0;k<n;++k) { spawn(x,y,off,speed);off=(u16)(off+step); }
}

/* Fait naitre UN tir ennemi en (x,y) (coin haut-gauche du 4x4, pixels).
 * Refuse si le plafond "cap" est atteint, s'il n'y a plus de place, ou si
 * le point est hors de la zone des tirs. La place est prise en haut de la
 * liste libre : aucune recherche. Le tir apparait au K_FRAME qui suit. */
static void spawn(s16 x,s16 y,u16 dir,u16 speed)
{
    u16 i;
    const u16 __far *d;
    if(alive_est>=cap || free_n==0) return;
    if(x<0 || x>(s16)XMAX || y<(s16)YMIN || y>(s16)YMAX) return;
    --free_n;i=(u16)((free_list[free_n]-(u16)(u32)bul)>>1);
    d=DIRS+(((speed<<6)+(dir&63))<<1);
    bul[i]=(u16)((u16)x<<8);bul[NB+i]=(u16)((u16)y<<8);
    bul[2*NB+i]=d[0];bul[3*NB+i]=d[1];
    ++alive_est;
}

/* ==========================================================================
 * ENNEMIS (positions en 1/16 de pixel ; sprites 8x8 de StarGunner)
 *   type 1 : marches d'escalier, tir vise en eventail de 3 toutes les ~1 s
 *   type 2 : file indienne en sinus, anneau lent de 8 toutes les ~1,4 s
 *   type 3 : fonce, freine en courbe, repart ; eventail rapide de 5 au
 *            freinage puis anneau de 12 au milieu de la courbe
 * ========================================================================== */
/* Sort le prochain ennemi de l'escadrille w, a droite de l'ecran. */
static void enemy_spawn(u16 w)
{
    u16 i;
    for(i=0;i<NE;++i) if(!etype[i]) break;
    if(i==NE) return;
    etype[i]=wv_type[w];et[i]=0;ephase[i]=(u16)(wv_idx[w]*12);eflash[i]=0;
    ex[i]=168*16;ebase[i]=(s16)wv_y[w];
    efire[i]=(u16)(12+((wv_idx[w]&3)<<2));         /* tirs decales dans la file */
    if(etype[i]==1) {
        ey[i]=(s16)(wv_y[w]+((wv_idx[w]&1) ? 10 : -10));evx[i]=-48;ehp[i]=2;
        edir[i]=(s16)((wv_idx[w]&1) ? 1 : -1);
    } else if(etype[i]==2) {
        if(ebase[i]<32) ebase[i]=32;               /* le sinus reste dans l'ecran */
        if(ebase[i]>112) ebase[i]=112;
        ey[i]=ebase[i];evx[i]=-40;ehp[i]=2;
    } else {
        ephase[i]=0;ey[i]=(s16)wv_y[w];evx[i]=-80;ehp[i]=5;edir[i]=(s16)(wv_y[w]<76 ? 1 : -1);
    }
    if(ey[i]<8) ey[i]=8;
    if(ey[i]>136) ey[i]=136;
    ey[i]=(s16)(ey[i]<<4);
    ++nenemies;++wv_idx[w];
}

static void enemies_update(void)
{
    u16 i,t;
    s16 x,y;
    for(i=0;i<NE;++i) {
        if(!etype[i]) continue;
        t=++et[i];
        if(eflash[i]) --eflash[i];
        if(etype[i]==1) {                       /* marches : 20 pas a plat, 12 qui
                                                 * montent ou descendent */
            ex[i]=(s16)(ex[i]+evx[i]);
            ephase[i]=(u16)(ephase[i]+2);
            if((ephase[i]&31)>=20) ey[i]=(s16)(ey[i]+(edir[i]<<5));
            if((ephase[i]&63)==0) edir[i]=(s16)-edir[i];
        } else if(etype[i]==2) {                /* sinus d'amplitude 24 px */
            ex[i]=(s16)(ex[i]+evx[i]);
            ephase[i]=(u16)(ephase[i]+2);
            ey[i]=(s16)((ebase[i]<<4)+(((s16)SIN64[(ephase[i]>>1)&63]*24)>>3));
        } else {                                /* arc : fonce jusqu'a x=112, freine
                                                 * en courbe (32 pas), puis repart */
            if(t<=100 && ex[i]>112*16) ex[i]=(s16)(ex[i]-80);
            else if(ephase[i]<64) {
                ephase[i]=(u16)(ephase[i]+2);ex[i]=(s16)(ex[i]-12);
                ey[i]=(s16)(ey[i]+((edir[i]*(s16)(ephase[i]>>2))<<1));
            } else ex[i]=(s16)(ex[i]-72);
        }
        x=(s16)(ex[i]>>4);y=(s16)(ey[i]>>4);
        if(x<-12 || y<0 || y>144) { etype[i]=0;--nenemies;continue; }   /* sorti */
        epx[i]=x;epy[i]=y;
        if(x>150 || x<8 || state) continue;     /* ne tire que dans l'ecran */
        /* tirs dans le plan (depuis le centre du sprite 8x8) */
        if(etype[i]==1) {
            if(--efire[i]==0) { efire[i]=32;fan((s16)(x+2),(s16)(y+2),aim(x,y),3,3,0); }
        } else if(etype[i]==2) {
            if(--efire[i]==0) { efire[i]=42;ring_of((s16)(x+2),(s16)(y+2),8,(u16)(tick&7),1); }
        } else if(ephase[i]==2) {
            fan((s16)(x+2),(s16)(y+2),aim(x,y),5,3,2);
        } else if(ephase[i]==32) {
            ring_of((s16)(x+2),(s16)(y+2),12,(u16)(tick&3),3);
        }
    }
}

/* Asteroide (sprites StarGunner) : types 1-2 = 16x16 (ast1), 3 = 8x16,
 * 4 = 16x8, 5 = 8x8. vx en pixels/image de StarGunner, double ici. */
static void ast_spawn(u16 type,s16 y,s16 vx)
{
    u16 i;
    for(i=0;i<NA;++i) if(!atype[i]) break;
    if(i==NA) return;
    atype[i]=type;ax[i]=168;ay[i]=y;avx[i]=(s16)(vx<<1);aflash[i]=0;
    if(type==1 || type==2) { aw[i]=16;ah[i]=16;ahp[i]=10; }
    else if(type==3) { aw[i]=8;ah[i]=16;ahp[i]=6; }
    else if(type==4) { aw[i]=16;ah[i]=8;ahp[i]=6; }
    else { aw[i]=8;ah[i]=8;ahp[i]=3; }
    if(ay[i]>(s16)(144-ah[i])) ay[i]=(s16)(144-ah[i]);
}

/* Arme le lanceur d'escadrille w (intervalle donne en images -> pas). */
static void start_wave(u16 w,u16 type,u16 count,u16 interval,u16 y)
{
    wv_type[w]=type;wv_left[w]=count;wv_int[w]=(u16)((interval+1)>>1);wv_y[w]=y;
    wv_t[w]=0;wv_idx[w]=0;
}

/* Lecteur du script STAGE + les 2 lanceurs d'escadrille. Une escadrille qui
 * arrive pendant qu'une autre sort encore prend le 2e lanceur. */
static void stage_update(void)
{
    u16 w;
    const s16 __far *e;
    for(w=0;w<2;++w) if(wv_left[w]) {
        if(wv_t[w]) --wv_t[w];
        else { enemy_spawn(w);wv_t[w]=wv_int[w];--wv_left[w]; }
    }
    if(st_end) return;
    if(st_wait) { --st_wait;return; }
    e=STAGE+st_idx*6;
    switch(e[1]) {
    case 0: st_end=1;return;
    case WAVE:
        start_wave((u16)(wv_left[0] ? 1 : 0),(u16)e[2],(u16)e[3],(u16)e[4],(u16)e[5]);break;
    case WAIT:
        if(nenemies>(u16)e[2] || wv_left[0] || wv_left[1]) return;
        break;
    case AST: ast_spawn((u16)e[2],e[3],e[4]);break;
    case SPEED: scroll_step=2;break;
    }
    st_wait=(u16)e[0];++st_idx;
}

/* ==========================================================================
 * BOSS (boss 1 de StarGunner, 24x32 = 12 sprites), 3 phases de bullet-hell
 *   phase 1 (vie > 400) : double spirale lente + eventail vise rapide
 *   phase 2 (> 200)     : anneaux de 16 (vitesses alternees) + petit eventail
 *   phase 3 (<= 200)    : eventail qui balaie + triple spirale, boss plus vif
 * Pendant tout le combat, une escorte de 8 ennemis arrive toutes les 3 s
 * (type 1, puis 2, puis 3 selon la phase).
 * ========================================================================== */
static void boss_update(void)
{
    s16 mx,my;
    u16 k;
    if(boss_flash) --boss_flash;
    ++boss_t;
    if(boss_state==0) {                         /* entree par la droite */
        boss_x=(s16)(boss_x-2);
        if(boss_x<=124) { boss_x=124;boss_state=1;boss_t=0; }
        return;
    }
    if(boss_state==2) {                         /* mort : explosions 2,5 s */
        if(boss_t&1) add_expl((s16)(boss_x+(rnd()&15)),(s16)(boss_y+(rnd()&15)+4));
        if(boss_t>=75) {
            boss_on=0;
            for(k=0;k<4;++k) burst((s16)(boss_x+(k&1)*12+4),(s16)(boss_y+k*8+4));
            for(k=0;k<NM;++k) drop_medal((s16)(boss_x+(rnd()&15)),(s16)(boss_y+(rnd()&31)),(u16)(1+(k%3)));
            state=2;state_t=0;show("STAGE CLEAR",0xFFFF,0);msg2="PRESS A";
        }
        return;
    }
    /* va-et-vient vertical, plus rapide en phase 3 */
    k=(u16)(boss_hp<=200 ? 4 : 2);
    if(boss_dir) { boss_y=(s16)(boss_y-k);if(boss_y<=20) boss_dir=0; }
    else { boss_y=(s16)(boss_y+k);if(boss_y>=104) boss_dir=1; }
    mx=(s16)(boss_x+2);my=(s16)(boss_y+14);     /* bouche du canon */
    /* escorte : les sprites continuent d'arriver pendant le combat */
    if(++escort_t>=90 && !wv_left[0]) {
        escort_t=0;
        start_wave(0,(u16)(boss_hp>400 ? 1 : (boss_hp>200 ? 2 : 3)),8,10,(u16)((ring&2) ? 36 : 108));
        ring=(u16)(ring+2);
    }
    if(boss_hp>400) {                           /* phase 1 */
        cap=100;
        spawn(mx,my,angle,1);spawn(mx,my,(u16)(angle+32),1);angle=(u16)(angle+3);
        if(boss_t%24==0) fan(mx,my,aim(mx,my),5,2,2);
    } else if(boss_hp>200) {                    /* phase 2 */
        cap=104;
        if((boss_t&7)==0) { ring_of(mx,my,16,ring,(u16)((ring&2) ? 3 : 1));ring=(u16)(ring+1); }
        if((boss_t&15)==4) fan(mx,my,aim(mx,my),3,4,2);
    } else {                                    /* phase 3 */
        cap=112;
        if(++fan_wait>=3) {
            fan_wait=0;fan_step=(u16)((fan_step+1)&15);
            k=fan_step;if(k>8) k=(u16)(16-k);   /* balayage aller-retour */
            fan(mx,my,(u16)(32+k-4),5,4,0);
        }
        if(boss_t&1) {
            spawn(mx,my,angle,3);spawn(mx,my,(u16)(angle+21),3);spawn(mx,my,(u16)(angle+42),3);
            angle=(u16)(angle+5);
        }
    }
}

/* ==========================================================================
 * DEGATS
 * ========================================================================== */
static void hurt_boss(u16 d)
{
    if(boss_state!=1) return;                   /* invulnerable a l'entree */
    boss_flash=1;
    if(boss_hp>d) boss_hp=(u16)(boss_hp-d);
    else {                                      /* vaincu : tirs et escorte stoppes */
        boss_hp=0;boss_state=2;boss_t=0;kill_bullets();
        wv_left[0]=wv_left[1]=0;
        score=(u16)(score+1000);
    }
}

static void hurt_enemy(u16 j,u16 d)
{
    eflash[j]=1;                                /* flash blanc (palette 2) */
    if(ehp[j]>d) { ehp[j]=(u16)(ehp[j]-d);return; }
    burst(epx[j],epy[j]);
    drop_medal(epx[j],epy[j],(u16)(etype[j]==3 ? 2 : 1));
    score=(u16)(score+(etype[j]==3 ? 30 : 10));
    etype[j]=0;--nenemies;++kills;
}

static void hurt_ast(u16 j,u16 d)
{
    aflash[j]=1;
    if(ahp[j]>d) { ahp[j]=(u16)(ahp[j]-d);return; }
    burst((s16)(ax[j]+(aw[j]>>1)-4),(s16)(ay[j]+(ah[j]>>1)-4));
    drop_medal(ax[j],ay[j],3);drop_medal((s16)(ax[j]+8),(s16)(ay[j]+6),3);
    /* anneau de "vengeance" : signature du bullet-hell, voulu */
    ring_of((s16)(ax[j]+(aw[j]>>1)-2),(s16)(ay[j]+(ah[j]>>1)-2),12,(u16)(tick&3),3);
    score=(u16)(score+5);atype[j]=0;
}

/* Bombe (OPTION) : efface les tirs, 10 degats a tout l'ecran, 30 au boss,
 * flash blanc, 1,5 s d'invincibilite. */
static void bomb(void)
{
    u16 j;
    --bombs;++bomb_count;kill_bullets();flash_t=8;inv=45;
    for(j=0;j<NE;++j) if(etype[j]) hurt_enemy(j,10);
    for(j=0;j<NA;++j) if(atype[j]) hurt_ast(j,10);
    if(boss_on) hurt_boss(30);
}

/* ==========================================================================
 * TIRS DU JOUEUR (sprites 8x8, 16 px par pas)
 * Point chaud mesure : on construit d'abord UNE liste compacte des cibles
 * vivantes (boites), puis chaque tir ne teste que cette liste. Sans cela,
 * cette fonction coutait ~78 lignes de balayage par pas.
 * ========================================================================== */
static void shots_update(void)
{
    u16 i,k,n,id;
    s16 x,y,x1,y0,y1;
    n=0;
    for(i=0;i<NE;++i) if(etype[i]) {
        tx0[n]=epx[i];tx1[n]=(s16)(epx[i]+8);ty0[n]=epy[i];ty1[n]=(s16)(epy[i]+8);tid[n]=i;++n;
    }
    for(i=0;i<NA;++i) if(atype[i]) {
        tx0[n]=ax[i];tx1[n]=(s16)(ax[i]+aw[i]);ty0[n]=ay[i];ty1[n]=(s16)(ay[i]+ah[i]);tid[n]=(u16)(0x100+i);++n;
    }
    if(boss_on && boss_state==1) {
        tx0[n]=(s16)(boss_x+2);tx1[n]=(s16)(boss_x+22);ty0[n]=(s16)(boss_y+2);ty1[n]=(s16)(boss_y+30);
        tid[n]=0x200;++n;
    }
    tn=n;
    for(i=0;i<NS;++i) {
        if(!son[i]) continue;
        x=(s16)(sx[i]+16);sx[i]=x;
        if(x>160) { son[i]=0;continue; }
        /* Le tir a balaye x-8..x+7 pendant ce pas (16 px) : en testant tout
         * le trajet, aucune cible ne peut etre sautee. Boite y+2..y+5. */
        x1=(s16)(x+8);x=(s16)(x-8);y=sy[i];y0=(s16)(y+2);y1=(s16)(y+6);
        for(k=0;k<n;++k) {
            if(x1<=tx0[k] || x>=tx1[k] || y1<=ty0[k] || y0>=ty1[k]) continue;
            id=tid[k];
            /* la cible a pu etre detruite par un tir precedent de ce pas */
            if(id<0x100) { if(!etype[id]) continue; hurt_enemy(id,1); }
            else if(id<0x200) { if(!atype[id-0x100]) continue; hurt_ast((u16)(id-0x100),1); }
            else hurt_boss(1);
            son[i]=0;break;
        }
    }
}

static void fire_shot(s16 x,s16 y)
{
    u16 i;
    for(i=0;i<NS;++i) if(!son[i]) { son[i]=1;sx[i]=x;sy[i]=y;return; }
}

/* ==========================================================================
 * LOGIQUE D'UN PAS
 * ========================================================================== */
static void game_logic(u8 keys,u8 pressed)
{
    u16 i,sp;
    s16 cx,cy;
    scroll=(u16)(scroll+scroll_step);
    if(++anim_t==3) { anim_t=0;if(++anim_f==3) anim_f=0; }
    if(msg_t && msg_t!=0xFFFF) --msg_t;
    if(inv) --inv;
    /* ---- joueur ---- */
    if(state) {                                 /* fin de partie : A relance */
        ++state_t;
        if(state_t>45 && (pressed&0x10)) init_game();
    } else if(dead_t) {                         /* mort : reapparition */
        if(--dead_t==0) { ship_x=16;ship_y=68;inv=75;bombs=3; }
    } else {
        focus=(u16)(keys&0x20);                 /* B : mode precis */
        sp=(u16)(focus ? 2 : 4);                /* 2 ou 1 px par image */
        cx=ship_x;cy=ship_y;
        if((keys&0x01) && ship_y>=8+(s16)sp) ship_y=(s16)(ship_y-sp);
        if((keys&0x02) && ship_y<=128-(s16)sp) ship_y=(s16)(ship_y+sp);
        if((keys&0x04) && ship_x>=(s16)sp) ship_x=(s16)(ship_x-sp);
        if((keys&0x08) && ship_x<=144-(s16)sp) ship_x=(s16)(ship_x+sp);
        /* trajet memorise seulement quand on bouge : les options se
         * regroupent quand le vaisseau s'arrete (comme Gradius) */
        if(cx!=ship_x || cy!=ship_y) {
            hist_i=(u16)((hist_i+1)&31);hist_x[hist_i]=ship_x;hist_y[hist_i]=ship_y;
        }
        if(fire_t) --fire_t;
        if((keys&0x10) && !fire_t) {            /* A : salve de 4 tous les 3 pas */
            fire_t=3;
            fire_shot((s16)(ship_x+10),(s16)(ship_y+1));fire_shot((s16)(ship_x+10),(s16)(ship_y+7));
            fire_shot((s16)(hist_x[(hist_i-5)&31]+8),(s16)(hist_y[(hist_i-5)&31]+4));
            fire_shot((s16)(hist_x[(hist_i-10)&31]+8),(s16)(hist_y[(hist_i-10)&31]+4));
        }
        if((pressed&0x40) && bombs) bomb();     /* OPTION : bombe */
    }
    PROF(1);shots_update();PROF(2);
    /* ---- script, puis boss quand le script est fini et l'ecran vide ---- */
    if(state==0) {
        stage_update();
        if(st_end && !boss_on && !nenemies && !wv_left[0] && !wv_left[1] && boss_state==0) {
            if(!warn_t) show("WARNING",75,1);
            if(++warn_t>=75) {
                boss_on=1;boss_state=0;boss_hp=BOSS_HP;boss_x=168;boss_y=60;boss_t=0;boss_dir=0;
                escort_t=0;angle=0;ring=0;
            }
        }
        if(boss_on) boss_update();
    } else {
        if(boss_on) boss_update();
        for(i=0;i<2;++i) wv_left[i]=0;          /* plus de renforts apres la fin */
    }
    PROF(3);enemies_update();medals_update();PROF(4);
    for(i=0;i<NA;++i) {
        if(!atype[i]) continue;
        if(aflash[i]) --aflash[i];
        ax[i]=(s16)(ax[i]+avx[i]);
        if(ax[i]<-16) atype[i]=0;
    }
    for(i=0;i<NX;++i) if(xt[i]) { if(++xt[i]>6) xt[i]=0; }
    /* ---- contact du corps du vaisseau (boite 8x6) avec ennemi, asteroide,
     *      boss. Les tirs ennemis sont testes a part, au pixel (main). ---- */
    if(state==0 && !dead_t && !inv) {
        cx=(s16)(ship_x+4);cy=(s16)(ship_y+5);
        for(i=0;i<NE;++i) if(etype[i] && cx+8>epx[i] && cx<epx[i]+8 && cy+6>epy[i] && cy<epy[i]+8) {
            hurt_enemy(i,10);kill_player();return;
        }
        for(i=0;i<NA;++i) if(atype[i] && cx+8>ax[i] && cx<ax[i]+aw[i] && cy+6>ay[i] && cy<ay[i]+ah[i]) {
            kill_player();return;
        }
        if(boss_on && cx+8>boss_x+2 && cx<boss_x+22 && cy+6>boss_y && cy<boss_y+32) kill_player();
    }
}

/* ==========================================================================
 * SPRITES
 * Table construite dans oam[]/oampal[] (RAM), copiee au VBlank par K_UPLOAD.
 * Mot 0 d'un sprite : tuile (bits 0..8) | priorite (bits 11..12) | miroirs ;
 * mot 1 : (y<<8)|x. Les coordonnees bouclent sur 256 : x negatif = bord
 * gauche partiellement visible (trainee, ennemis qui sortent).
 * ORDRE = PRIORITE : si les 64 sont pris, ce qui vient en dernier saute
 * (compte dans spr_over) : vaisseau, point d'impact, options, boss, ennemis,
 * asteroides, tirs du joueur, medailles, explosions, trainee.
 * PUT ecrit directement, sans appel de fonction (point chaud mesure :
 * ~40-56 lignes de balayage par pas avec un appel par sprite).
 * ========================================================================== */
#define PUT(t,x,y,p) if(n<64) { o[0]=(u16)((t)|PRIO);o[1]=(u16)(((u16)(u8)(y)<<8)|(u8)(x));o+=2;*pp++=(u8)(p);++n; } else ++spr_over

static void build_oam(void)
{
    u16 i,r,c,t,n,pal;
    s16 x,y;
    u16 *o;
    u8 *pp;
    n=0;o=oam;pp=(u8 *)oampal;
    /* vaisseau 16x16 (clignote pendant l'invincibilite) */
    if(!dead_t && state!=1 && !(inv&2)) {
        t=(u16)(T_SHIP+(anim_f<<2));x=ship_x;y=ship_y;
        PUT(t,x,y,0);PUT(t+1,x+8,y,0);PUT(t+2,x,y+8,0);PUT(t+3,x+8,y+8,0);
        /* mode precis : point d'impact, priorite 11 = devant tout */
        if(focus && n<64) { PUT(T_HIT,x+4,y+4,9); o[-2]=(u16)(T_HIT|0x1800u); }
    }
    /* 2 options : positions passees du vaisseau (5 et 10 deplacements avant) */
    if(!dead_t && state!=1) {
        r=(u16)((hist_i-5)&31);c=(u16)((hist_i-10)&31);
        PUT(T_OPT,hist_x[r]+4,hist_y[r]+4,0);
        PUT(T_OPT,hist_x[c]+4,hist_y[c]+4,0);
    }
    /* boss 3x4 tuiles, palette 2 (blanche) quand il est touche */
    if(boss_on) {
        t=T_BOSS;y=boss_y;pal=(u16)(boss_flash ? 2 : 1);
        for(r=0;r<4;++r) {
            PUT(t,boss_x,y,pal);PUT(t+1,boss_x+8,y,pal);PUT(t+2,boss_x+16,y,pal);
            t=(u16)(t+3);y=(s16)(y+8);
        }
    }
    /* ennemis : tuile et palette selon le type (palettes 3..5) */
    for(i=0;i<NE;++i) if(etype[i]) {
        t=(u16)(T_EN1-1+etype[i]);pal=(u16)(eflash[i] ? 2 : 2+etype[i]);
        PUT(t,epx[i],epy[i],pal);
    }
    for(i=0;i<NA;++i) if(atype[i]) {
        c=(u16)(aflash[i] ? 2 : 6);x=ax[i];y=ay[i];
        if(atype[i]<=2) { PUT(T_AST1,x,y,c);PUT(T_AST1+1,x+8,y,c);PUT(T_AST1+2,x,y+8,c);PUT(T_AST1+3,x+8,y+8,c); }
        else if(atype[i]==3) { PUT(T_AST3,x,y,c);PUT(T_AST3+1,x,y+8,c); }
        else if(atype[i]==4) { PUT(T_AST4,x,y,c);PUT(T_AST4+1,x+8,y,c); }
        else { PUT(T_AST5,x,y,c); }
    }
    for(i=0;i<NS;++i) if(son[i]) { PUT(T_SHOT,sx[i],sy[i],8); }
    for(i=0;i<NM;++i) if(mt[i]) { t=(u16)(T_MED1-1+mt[i]); PUT(t,mx_[i],my_[i],(u16)(10+mt[i])); }
    for(i=0;i<NX;++i) if(xt[i]) { t=(u16)(T_EXPL+((xt[i]-1)>>1)); PUT(t,xx[i],xy[i],7); }
    /* trainee du reacteur : 4 sprites derriere le vaisseau, 2 poses
     * alternees. Vaisseau colle a gauche : 2 seulement sont visibles. */
    if(!dead_t && state!=1) {
        t=(u16)(T_TRAIL+(tick&1));x=(s16)(ship_x-6);y=(s16)(ship_y+4);
        PUT(t,x,y,10);t^=1;PUT(t,x-7,y,10);t^=1;PUT(t,x-13,y,10);t^=1;PUT(t,x-18,y,10);
    }
    spr_used=n;
    if(n>spr_peak) spr_peak=n;
    /* masque (priorite 0) les sprites utilises au pas precedent mais plus maintenant */
    for(i=n;i<spr_prev;++i) oam[i<<1]=0;
    spr_prev=n;
}

/* ==========================================================================
 * TEXTE ET COLLISION DANS LE PLAN
 * ========================================================================== */
/* Message centre sur la ligne row, ecrit dans la carte RAM du plan APRES
 * K_FRAME (qui l'efface a chaque pas). Tuiles de police, palette 1. */
static void line_text(u16 row,const char __far *s)
{
    u16 n,c;
    u16 *p;
    const char __far *q;
    n=0;q=s;while(*q) { ++n;++q; }
    p=cellmap+(row<<5)+((20-n)>>1);
    while(*s) { c=(u16)(u8)*s++;*p++=(u16)(c==32 ? 0 : c+FONT_BASE-32+0x200); }
}

static void overlay(void)
{
    if(msg_t && !(msg_blink && (msg_t&8))) line_text(8,msg);
    if(msg2 && state && state_t>45 && (state_t&16)) line_text(11,msg2);
}

/* Valeur 0..3 du pixel (px,py) du plan des tirs, lue dans la carte RAM et
 * la tuile (atlas en ROM ou fusion en RAM). 0 = pas de tir. Les cases de
 * texte (>= FONT_BASE) ne comptent pas. C'est tout le test de touche :
 * son cout ne depend pas du nombre de tirs. */
static u16 pixel_at(u16 px,u16 py)
{
    u16 c,w;
    c=cellmap[((py>>3)<<5)+(px>>3)];
    if(c==0 || c>=FONT_BASE) return 0;
    if(c<COMP_BASE) w=ATLAS[((c-1)<<3)+(py&7)];
    else w=patterns[((c-COMP_BASE)<<3)+(py&7)];
    return (u16)((w>>((7-(px&7))<<1))&3);
}

/* ==========================================================================
 * BAS NIVEAU
 * ========================================================================== */
/* Copie de n mots vers la RAM video, en nourrissant le chien de garde. */
static void load_words(u16 dst,const u16 __far *src,u16 n)
{
    u16 i;
    for(i=0;i<n;++i) { R16(dst+i*2)=src[i];if((i&63)==0) R8(0x6F)=0x4E; }
}
/* Copie d'un noyau en RAM ; refuse s'il deborde sur le suivant. */
static void copy_kernel(u16 dst,const u8 __far *src,u16 length,u16 room)
{
    u16 i;
    if(length>room) { ++kernel_errors;return; }
    for(i=0;i<length;++i) R8(dst+i)=src[i];
}
/* Interruption VBlank : chien de garde + compteur. Rien d'autre. */
static void __interrupt vblank(void) { R8(0x6F)=0x4E;++vblanks; }
/* Extinction demandee (pile faible ou bouton) : appel BIOS d'arret. */
static void power_check(void)
{
    if(R8(0x6F85) || (R8(0x6F82)&0x80)) {
        __asm("ldb ra3, 3");__asm("ldb rw3, 0");__asm("swi 1");
    }
}
/* Texte du bandeau, ecrit directement dans la carte SCR1 (VBlank). */
static void text(u16 cell,const char __far *s)
{
    u16 c;      /* 16 bits expres : cc900 additionnerait les octets en 8 bits */
    while(*s) { c=(u16)(u8)*s++;R16(0x9000+cell*2)=(u16)(c==32 ? 0 : c+FONT_BASE-32+0x200);++cell; }
}
/* Nombre en decimal sur "digits" chiffres, cadre a droite. */
static void num(u16 cell,u16 v,u16 digits)
{
    while(digits) {
        --digits;
        R16(0x9000+(cell+digits)*2)=(u16)(FONT_BASE+16+v%10+0x200);
        v=(u16)(v/10);
    }
}
