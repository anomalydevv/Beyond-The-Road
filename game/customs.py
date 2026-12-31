"""Vehicle finishes. A preview and a purchase use the same panel selection."""

from random import choice

from .layout import MODELS, PROFILE, SLOTS, cabin, part
from .mesh import BLACK, IVORY, SILVER

SPRAYS = {
    "redcan": 0xC92E23,
    "bluecan": 0x205CCA,
    "greencan": 0x2C9D50,
    "goldcan": 0xF8AF25,
    "blackcan": 0x1E2229,
    "whitecan": 0xECE7D7,
}
FINISHES = {
    **SPRAYS,
    "copper": 0xC76232, "teal": 0x15ABA6, "plum": 0x803C84, "slate": 0x49677C,
    "sand": 0xD4B179, "lime": 0x97C635, "wine": 0x8F223C, "silver": 0xA8B5BB,
    "indigo": 0x47389E, "sky": 0x52B5E0,
}
DECALS = {"race": 1, "bolt": 2, "cleaner": 0}
PHOTOS = ("mahmut", "ismail", "baran", "spor", "ekip", "ibo", "ibo2")
STICKERS = (*PHOTOS, *DECALS)


def projection(model, panel, ratio):
    # Local coordinates stay attached when a door swings or a hood opens.
    sport = model in ("sport", "poyraz")
    if panel == "hood":
        width, length = MODELS[model][1:3]
        depth = length / 2 + cabin(model)[0]
        # Keep the portrait clear of the two slatted vents.
        start = depth * 0.457 if sport else 0.24
        end = depth * 0.955
        h = min(end - start, (width - 0.61) / ratio)
        return 0, -(start + end) / 2, -1 / (h * ratio), -1 / h
    _, _, waist, span = PROFILE[model]
    # The lower trim crosses at 0.206 m. Leave the handle side free.
    low, high = 0.25, waist - 0.413 - (0.31 if model in ("pickup", "truck", "van") else 0.13)
    if sport:
        low, high = 0.012, 0.37
    elif high - low < 0.15:
        low, high = 0.018, 0.166
    h = min(high - low, span * 0.55 / ratio)
    side = 1 if SLOTS[model][panel][0] < 0 else -1
    return span * 0.36, (low + high) / 2, side / (h * ratio), -1 / h


def factory_paint():
    return choice(tuple(FINISHES))


def transfer(c, slot, obj):
    if c.get("paint") and part(slot) in ("door", "hood", "trunk", "rear"):
        obj["paint"] = c["paint"]
    if photo := c.get("stickers", {}).pop(slot, None):
        obj["sticker"] = photo


def preview(w, slot, target):
    if not target or target[0] != "car":
        return None, "Kaputa veya kapıya yaklaş"
    _, key, panel = target
    c = w["cars"][key]
    if abs(c["speed"]) > 0.55 or c["flip"]:
        return None, "Önce aracı durdur ve düzelt"
    photos = c.get("stickers", {}).copy()
    design = c.get("decal")
    if slot in PHOTOS:
        if panel not in c["parts"] or part(panel) not in ("hood", "door"):
            return None, "Kaputun veya kapının ortasına bak"
        if photos.get(panel) == slot:
            return None, "Burada aynı çıkartma var"
        photos[panel] = slot
        message = "Kaputa yapıştırıldı" if panel == "hood" else "Kapıya yapıştırıldı"
    elif slot == "cleaner" and panel in photos:
        del photos[panel]
        message = "Çıkartma söküldü"
    else:
        if not any(s.startswith("door") for s in c["parts"]):
            return None, "Önce kapı tak"
        if slot == "cleaner" and (panel == "hood" or not DECALS.get(design)):
            return None, "Sökülecek çıkartmaya bak"
        if slot != "cleaner" and all(s in photos for s in c["parts"] if s.startswith("door")):
            return None, "Önce bir kapıdaki fotoğrafı sök"
        if design == slot:
            return None, "Bu desen zaten takılı"
        design = slot
        message = "Kapı çıkartmaları yenilendi" if DECALS[slot] else "Çıkartmalar söküldü"
    return dict(c, stickers=photos, decal=design), message


def equipment(g, k):
    if k in SPRAYS:
        for lo, hi, r, color in (
            (-0.135, 0.11, 0.059, SPRAYS[k]),
            (-0.14, -0.129, 0.06, SILVER),
            (0.108, 0.119, 0.06, SILVER),
            (0.119, 0.135, 0.044, BLACK),
            (0.135, 0.16, 0.02, IVORY),
            (-0.043, 0.04, 0.06, IVORY),
        ):
            g.rod((0, lo, 0), (0, hi, 0), r, color, 16)
        g.lettering("D", 0, 0, 0.061, 0.009, BLACK, True)
        g.box(0, 0.149, 0.02, 0.011, 0.009, 0.005, BLACK)
    else:
        g.chamfer(0, 0, 0, 0.33, 0.205, 0.021, 0.006, IVORY)
        for sign in (-1, 1):
            if k == "race":
                for i in range(6):
                    for j in range(3):
                        if (i + j) % 2 == 0:
                            g.box((i - 2.5) * 0.05, (j - 1) * 0.05, 0.011 * sign, 0.05, 0.05, 0.002, BLACK)
            elif k in PHOTOS:
                g.box(0, 0, 0.011 * sign, 0.30, 0.18, 0.002, 0x246564)
                g.lettering(k.upper(), 0, 0, 0.013 * sign, 0.009, IVORY, sign > 0)
            else:
                g.lettering("X" if k == "cleaner" else "V", 0, 0, 0.012 * sign, 0.019, 0xCF401C, sign > 0)


def finish(c, door=False):
    color = FINISHES.get(c.get("paint"), 0)
    design = DECALS.get(c.get("decal"), 0) if door else 0
    return ((color >> 16) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255, design)


def apply(w, p, o, target):
    if not target or target[0] != "car":
        return "Aracın gövdesine yaklaş ve nişan al"
    c = w["cars"][target[1]]
    if abs(c["speed"]) > 0.55:
        return "Önce aracı durdur"
    slot = o["slot"]
    if slot in SPRAYS:
        c["paint"] = slot
        for key in ["body", *c["parts"]]:
            if key == "body" or key.startswith(("hood", "door", "trunk", "rear")):
                c["rust"][key] = 0.0
        message = "Araç boyandı"
    else:
        result, message = preview(w, slot, target)
        if result is None:
            return message
        c.update(stickers=result["stickers"], decal=result["decal"])
    del w["items"][p["hold"]]
    p.update(hold="", snap=False)
    return message
