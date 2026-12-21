/* portique.py : portique de VESPER. ASCII. 1 contour, 2 corps, 3 arete */
/* allume = PAL_FROIDE ; eteint = PAL_PORTIQUE, a ecrire a la place de PAL_VEILLE */
/* clignotement : 30 images eteint, 10 images PAL_FROIDE, seulement pour les sprites dont dy = 0 (la poutre) */
static const u16 __far PAL_PORTIQUE[4] = {0x0000,0x0310,0x0A65,0x0DB9};

#define PORTIQUE48_NT 8
#define PORTIQUE48_N 16
#define PORTIQUE48_LARGEUR 32   /* interieur, le plus etroit */
#define PORTIQUE48_VIDE 8   /* premiere ligne sous la poutre */
static const u16 __far PORTIQUE48_TUILES[64] = {
0x0140,0x07D0,0x0790,0x0795,0x07FF,0x07AA,0x07AA,0x0795,
0x0000,0x0000,0x0000,0x5555,0xFFFF,0xAAAA,0xAAAA,0x5555,
0x0055,0x01AF,0x06BF,0x56AA,0xFFFF,0xAAAA,0xAAAA,0x5555,
0x07A4,0x07A4,0x07A4,0x07A4,0x07A4,0x07A4,0x07A4,0x07A4,
0x07A4,0x07A4,0x07A4,0x07A4,0x1E90,0x1E90,0x1E90,0x1E90,
0x1E90,0x1E90,0x1E90,0x1E90,0x1E90,0x1E90,0x1E90,0x1E90,
0x1E90,0x7A40,0x7A40,0x7A40,0x7A40,0x7A40,0x7A40,0x7A40,
0x7A40,0x7A40,0x7FD0,0x7AA4,0x7FFD,0x7AA9,0x6AA9,0x5555
};
/* dx, dy, tuile, 1 = retournee gauche-droite */
static const u8 __far PORTIQUE48_LISTE[64] = {0,0,0,0,  8,0,1,0,  16,0,2,0,  24,0,2,1,  32,0,1,0,  40,0,0,1,  0,8,3,0,  40,8,3,1,  0,16,4,0,  40,16,4,1,  0,24,5,0,  40,24,5,1,  0,32,6,0,  40,32,6,1,  0,40,7,0,  40,40,7,1};

#define PORTIQUE32_NT 5
#define PORTIQUE32_N 10
#define PORTIQUE32_LARGEUR 16   /* interieur, le plus etroit */
#define PORTIQUE32_VIDE 8   /* premiere ligne sous la poutre */
static const u16 __far PORTIQUE32_TUILES[40] = {
0x0001,0x0007,0x0007,0x0007,0x0007,0x0007,0x001E,0x001E,
0x4000,0x4005,0x401B,0x401B,0x555A,0xFFFF,0xAAAA,0x5555,
0x0079,0x0079,0x0079,0x0079,0x0079,0x0079,0x0079,0x01E9,
0x01E4,0x01E4,0x01E4,0x01E4,0x01E4,0x01E4,0x07A4,0x0790,
0x0790,0x0790,0x0790,0x0790,0x1FF4,0x7AAD,0x6AA9,0x5555
};
/* dx, dy, tuile, 1 = retournee gauche-droite */
static const u8 __far PORTIQUE32_LISTE[40] = {0,0,0,0,  8,0,1,0,  16,0,1,1,  24,0,0,1,  0,8,2,0,  24,8,2,1,  0,16,3,0,  24,16,3,1,  0,24,4,0,  24,24,4,1};

#define PORTIQUE24_NT 4
#define PORTIQUE24_N 7
#define PORTIQUE24_LARGEUR 8   /* interieur, le plus etroit */
#define PORTIQUE24_VIDE 8   /* premiere ligne sous la poutre */
static const u16 __far PORTIQUE24_TUILES[32] = {
0x0014,0x0074,0x0074,0x0074,0x0075,0x007F,0x007A,0x0079,
0x0000,0x0000,0x0550,0x1BE4,0x5AA5,0xFFFF,0xAAAA,0x5555,
0x01E9,0x01E4,0x01E4,0x01E4,0x01E4,0x07A4,0x0790,0x0790,
0x0790,0x1E90,0x1E40,0x1E40,0x1E40,0x7FF4,0x7AA4,0x5554
};
/* dx, dy, tuile, 1 = retournee gauche-droite */
static const u8 __far PORTIQUE24_LISTE[28] = {0,0,0,0,  8,0,1,0,  16,0,0,1,  0,8,2,0,  16,8,2,1,  0,16,3,0,  16,16,3,1};

#define PORTIQUE16_NT 2
#define PORTIQUE16_N 4
#define PORTIQUE16_LARGEUR 6   /* interieur, le plus etroit */
#define PORTIQUE16_VIDE 6   /* premiere ligne sous la poutre */
static const u16 __far PORTIQUE16_TUILES[16] = {
0x0140,0x0741,0x0757,0x07FF,0x07AA,0x0755,0x0740,0x0740,
0x1E40,0x1D00,0x1D00,0x1D00,0x7900,0x7900,0x7F40,0x5540
};
/* dx, dy, tuile, 1 = retournee gauche-droite */
static const u8 __far PORTIQUE16_LISTE[16] = {0,0,0,0,  8,0,0,1,  0,8,1,0,  8,8,1,1};

#define PORTIQUE8_NT 1
#define PORTIQUE8_N 1
#define PORTIQUE8_LARGEUR 4   /* interieur, le plus etroit */
#define PORTIQUE8_VIDE 4   /* premiere ligne sous la poutre */
static const u16 __far PORTIQUE8_TUILES[8] = {
0x1004,0x355C,0x3FFC,0x2558,0x2008,0x6009,0x6009,0xE00B
};
/* dx, dy, tuile, 1 = retournee gauche-droite */
static const u8 __far PORTIQUE8_LISTE[4] = {0,0,0,0};
