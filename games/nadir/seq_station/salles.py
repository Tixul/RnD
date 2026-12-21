"""Salles de la STATION (16 cases de large). Ordre = relais.
'#' mur  '.' sol  'D' porte du sas  'O' support de fusible  'L' interrupteur  'S' depart  'F' fusible
'V' dormeur  'c' caisse  'd' porte a ouvrir (A)  'X' sortie"""
QUAI = ["################",
        "####DO##########",
        "#......#.......#",
        "#......#.....F.#",
        "#.cc.......##..#",
        "#.##...##..##..#",
        "#......##......#",
        "#.........V....#",
        "#L##.##....##..#",
        "#..#.##....##..#",
        "#....#.........#",
        "#S...#....cc...#",
        "################"]

# LA VERRIERE : 8 couloirs de 2 cases, du bas vers le haut ; on va a droite, puis a gauche, etc.
# (rangee du haut, rangee du bas), de gauche a droite, colonnes 1..14
COULOIRS = [("..............", ".S.....c......"),     # 0 ->
            ("......c.......", "..........c..."),     # 1 <-
            ("...c......c...", "......c......."),     # 2 ->
            ("...c..d.......", "......d..c...."),     # 3 <-  porte
            ("....c....c....", "......cc......"),     # 4 ->
            ("...cc.....c...", ".......c......"),     # 5 <-
            ("....c...d.....", "......c.d.c..."),     # 6 ->  porte
            ("X....c....c...", "........c.....")]     # 7 <-  sortie a gauche


def verriere():
    L = ["#" * 16]
    for i in reversed(range(len(COULOIRS))):
        h, b = COULOIRS[i]
        L += ["#" + h + "#", "#" + b + "#"]
        if i:                                  # ouverture entre i-1 et i, au bout du couloir i-1
            L.append("#" * 13 + "..#" if i % 2 else "#..".ljust(16, "#"))
    L.append("#" * 16)
    return L


# LES COURSIVES : une patrouille (oeil ouvert) sur son rail ; on passe derriere, lampe eteinte
COURSIVES = ["################",
             "##OD############",
             "#......#.......#",
             "#......#.....F.#",
             "#..c...#....c..#",
             "####.#####.#####",
             "#..............#",
             "#P.............#",
             "#..c.....c.....#",
             "#L####.####.####",
             "#......#.......#",
             "#S.....#.......#",
             "################"]

# LA RESERVE : deux dormeurs, des caisses pour casser le rayon ; memoire cachee 'M' derriere les caisses du bas
RESERVE = ["################",
           "##OD############",
           "#..............#",
           "#.c.cc....cc...#",
           "#.c....V..c..c.#",
           "#.....c......c.#",
           "#..cc..c..cc...#",
           "#..c.........F.#",
           "#L#####..#######",
           "#......V.......#",
           "#..cc.....c..cc#",
           "#S....c...c..M.#",
           "################"]

# LE SAS : la sentinelle garde la porte ; la lampe l'attire
SAS = ["################",
       "#######OD#######",
       "#....#....#....#",
       "#....#.T..#....#",
       "#.c..##..##..c.#",
       "#..............#",
       "#.....c..c.....#",
       "#.c..........c.#",
       "####..####..##L#",
       "#....c....c....#",
       "#.....V.cc....F#",
       "#S......cc.....#",
       "################"]

# LE REACTEUR : prendre la cellule 'F' rallume tout ; de mur en mur jusqu'au sas.
# 'V' dormeur, 'P' patrouille horizontale, 'Q' patrouille verticale, 'T' sentinelle
REACTEUR = ["################",
            "############D###",
            "#......c..P....#",
            "#...c..........#",
            "#..#############",
            "#....c...c...c.#",
            "#......T.......#",
            "#...c.....c....#",
            "#############..#",
            "#F...c.....c...#",
            "#..c......P....#",
            "#S......c......#",
            "################"]

SALLES = [('QUAI', QUAI, 0), ('COURSIVES', COURSIVES, 0), ('RESERVE', RESERVE, 0), ('SAS', SAS, 0),
          ('REACTEUR', REACTEUR, 2), ('VERRIERE', verriere(), 1)]   # nom, plan, genre (0 noir, 1 fuite, 2 rallumee)

# decor pose : givre (x, y, 0 seul / 1-2 moities) et pieces de mur de 2 cases (x, y, nom)
DECO = {'QUAI': ([(5, 4, 1), (6, 4, 2), (13, 8, 0)], [(8, 1, 'HUBLOT')]),
        'COURSIVES': ([(9, 3, 0), (12, 8, 1), (13, 8, 2)], [(12, 1, 'CASIERS')]),
        'RESERVE': ([(13, 11, 0), (5, 7, 1), (6, 7, 2)], [(9, 1, 'CABLES')]),
        'SAS': ([(3, 6, 0), (11, 5, 1), (12, 5, 2)], [(2, 1, 'TUYAUX')]),
        'REACTEUR': ([(8, 3, 1), (9, 3, 2), (2, 6, 0)], [(4, 1, 'TUYAUX')]),
        'VERRIERE': ([(9, 22, 1), (10, 22, 2), (5, 13, 0)], [(4, 21, 'HUBLOT'), (8, 9, 'CASIERS')])}

# salle 4 : panneau mural creve ; il s'allume une fois a l'entree et montre que la lumiere attire la sentinelle
PANNEAU = {'SAS': (10, 4)}
