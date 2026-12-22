"""NGPC sprites in LAYERS: a character = 1 to 3 stacked layers, each with ONE palette of 3 colours + transparent for the
whole character (the upper layer hides the one below). Cost = the NON-EMPTY 8x8 tiles of each layer, deduplicated over
all the frames (H/V mirrors included: free on the NGPC).

    from sprite_ngpc import Perso
    p = Perso("explo", 24, 24, [("combinaison", (0x311, 0xD52, 0xF94)), ("blancs", (...))])
    p.image("attente", [calque0 (np.uint8 h x l, 0..3), calque1, ...], duree_ms)
    p.livrer(dossier)
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 13)
FONDS = {"nuit": (24, 30, 52), "ciel": (150, 200, 230), "noir": (0, 0, 0)}


def rgb(c):
    return ((c >> 8) * 17, ((c >> 4) & 15) * 17, (c & 15) * 17)


class Perso:
    def __init__(self, nom, l, h, calques, cadre_max=(32, 32)):
        assert l % 8 == 0 and h % 8 == 0
        self.nom, self.l, self.h = nom, l, h
        self.calques = calques                  # [(name, (c1, c2, c3))]: indices 1, 2, 3
        self.anims = {}                         # name -> [(list of layers, duration)]
        self.cadre_max = cadre_max
        self.notes = []

    def image(self, anim, calques, duree=100):
        assert len(calques) == len(self.calques)
        for c in calques:
            assert c.shape == (self.h, self.l), (anim, c.shape)
        self.anims.setdefault(anim, []).append(([np.asarray(c, np.uint8) for c in calques], duree))

    # ------------------------------------------------------------------------------------------------ rendering
    def rendu(self, calques, fond=None):
        a = np.zeros((self.h, self.l, 4), np.uint8)
        if fond is not None:
            a[:, :, :3] = fond
            a[:, :, 3] = 255
        for (nom, pal), c in zip(self.calques, calques):
            for i in (1, 2, 3):
                m = c == i
                a[m, :3] = rgb(pal[i - 1])
                a[m, 3] = 255
        return Image.fromarray(a, "RGBA")

    def boite(self):
        """Bounding box of the drawn pixels, over all frames (to check the frame size)."""
        x0, y0, x1, y1 = self.l, self.h, 0, 0
        for ims in self.anims.values():
            for cs, _ in ims:
                m = np.zeros((self.h, self.l), bool)
                for c in cs:
                    m |= c > 0
                ys, xs = np.nonzero(m)
                if len(xs):
                    x0, y0, x1, y1 = min(x0, xs.min()), min(y0, ys.min()), max(x1, xs.max()), max(y1, ys.max())
        return x0, y0, x1 - x0 + 1, y1 - y0 + 1

    def tuiles(self):
        """Unique tiles per layer (H, V, HV mirrors deduplicated) and number of tiles placed per frame (hardware
        sprites used)."""
        uniques = {}
        par_image = []
        for ims in self.anims.values():
            for cs, _ in ims:
                n = 0
                for k, c in enumerate(cs):
                    for ty in range(self.h // 8):
                        for tx in range(self.l // 8):
                            t = c[ty * 8:ty * 8 + 8, tx * 8:tx * 8 + 8]
                            if not t.any():
                                continue
                            n += 1
                            cle = min(t.tobytes(), t[:, ::-1].tobytes(), t[::-1].tobytes(), t[::-1, ::-1].tobytes())
                            uniques[(k, cle)] = 1
                par_image.append(n)
        return len(uniques), max(par_image), sum(par_image) / len(par_image)

    # ------------------------------------------------------------------------------------------------ export
    def livrer(self, dossier, z=4, extra_scene=None):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        # sheet: one row per animation, on a night background, xz, with names
        n_max = max(len(v) for v in self.anims.values())
        case = (self.l + 4) * z
        marge = 110
        W = marge + n_max * case
        H = 30 + len(self.anims) * (self.h * z + 10)
        pl = Image.new("RGB", (W, H), (30, 34, 48))
        d = ImageDraw.Draw(pl)
        x0b, y0b, lb, hb = self.boite()
        nt, maxi, moy = self.tuiles()
        d.text((6, 6), f"{self.nom}: frame {self.l}x{self.h}, drawing {lb}x{hb}, {nt} unique tiles, "
                       f"{maxi} 8x8 sprites at most per frame, palettes: "
                       + ", ".join(f"{n}" for n, _ in self.calques), fill=(230, 230, 230), font=POLICE)
        y = 30
        for anim, ims in self.anims.items():
            d.text((6, y + 4), anim, fill=(255, 210, 120), font=POLICE)
            for i, (cs, _) in enumerate(ims):
                im = self.rendu(cs, FONDS["nuit"]).resize((self.l * z, self.h * z), Image.NEAREST)
                pl.paste(im, (marge + i * case, y))
                for t in range(1, self.l // 8):
                    d.line([(marge + i * case + t * 8 * z, y), (marge + i * case + t * 8 * z, y + 2)], fill=(90, 90, 110))
            y += self.h * z + 10
        pl.save(dossier / f"_planche_{self.nom}.png")
        # x1 sheet: each layer on its own (what goes to VRAM) + composite
        n_tot = sum(len(v) for v in self.anims.values())
        f = Image.new("RGBA", (self.l * n_tot, self.h * (len(self.calques) + 1)), (0, 0, 0, 0))
        i = 0
        for anim, ims in self.anims.items():
            for cs, _ in ims:
                for k in range(len(self.calques)):
                    vide = [np.zeros_like(c) for c in cs]
                    vide[k] = cs[k]
                    f.alpha_composite(self.rendu(vide), (i * self.l, k * self.h))
                f.alpha_composite(self.rendu(cs), (i * self.l, len(self.calques) * self.h))
                i += 1
        f.save(dossier / f"{self.nom}_feuille.png")
        # 3 backgrounds x1 and x3 (readability, after Pedro Medeiros: silhouette on night / sky / black)
        lig = Image.new("RGB", (self.l * n_tot, self.h * 3))
        i = 0
        for anim, ims in self.anims.items():
            for cs, _ in ims:
                for j, fd in enumerate(FONDS.values()):
                    lig.paste(self.rendu(cs, fd), (i * self.l, j * self.h))
                i += 1
        lig.save(dossier / f"_3fonds_x1_{self.nom}.png")
        lig.resize((lig.width * 3, lig.height * 3), Image.NEAREST).save(dossier / f"_3fonds_x3_{self.nom}.png")
        # one GIF per animation (x4)
        for anim, ims in self.anims.items():
            fr = [self.rendu(cs, FONDS["nuit"]).convert("RGB").resize((self.l * 4, self.h * 4), Image.NEAREST)
                  for cs, _ in ims]
            fr[0].save(dossier / f"gif_{anim}.gif", save_all=True, append_images=fr[1:],
                       duration=[du for _, du in ims], loop=0)
        meta = {"nom": self.nom, "cadre": [self.l, self.h], "dessin": [int(lb), int(hb)],
                "tuiles_uniques": nt, "sprites_max_par_image": maxi,
                "calques": [{"nom": n, "palette": [f"0x{c:03X}" for c in pal]} for n, pal in self.calques],
                "animations": {a: {"images": len(v), "durees_ms": [du for _, du in v]} for a, v in self.anims.items()},
                "notes": self.notes}
        (dossier / f"{self.nom}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")
        cm = self.cadre_max
        ok = lb <= cm[0] and hb <= cm[1]
        print(f"{self.nom}: frame {self.l}x{self.h}, drawing {lb}x{hb} ({'OK' if ok else 'TOO BIG'}), "
              f"{nt} unique tiles, {maxi} sprites max/frame ({moy:.1f} on average)")
        return pl
