"""Physical paint cans and door graphics."""

from .mesh import BLACK, IVORY, SILVER

SPRAYS = {
    "redcan": 0xC92E23,
    "bluecan": 0x205CCA,
    "greencan": 0x2C9D50,
    "goldcan": 0xF8AF25,
    "blackcan": 0x1E2229,
    "whitecan": 0xECE7D7,
}
DECALS = {"race": 1, "bolt": 2, "cleaner": 0}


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
            else:
                g.lettering("X" if k == "cleaner" else "V", 0, 0, 0.012 * sign, 0.019, 0xCF401C, sign > 0)


def finish(c, door=False):
    color = SPRAYS.get(c.get("paint"), 0)
    design = DECALS.get(c.get("decal"), 0) if door else 0
    return ((color >> 16) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255, design)


def apply(w, p, o, target):
    if not target or target[0] != "car":
        return "Arac?n g?vdesine yakla? ve ni?an al"
    c = w["cars"][target[1]]
    if abs(c["speed"]) > 0.55:
        return "?nce arac? durdur"
    slot = o["slot"]
    if slot in SPRAYS:
        c["paint"] = slot
        for key in ["body", *c["parts"]]:
            if key == "body" or key.startswith(("hood", "door", "trunk", "rear")):
                c["rust"][key] = 0.0
        message = "Ara? boyand?"
    else:
        if not any(s.startswith("door") for s in c["parts"]):
            return "?nce kap? tak"
        c["decal"] = slot
        message = "Kap? ??kartmalar? yenilendi" if DECALS[slot] else "??kartmalar s?k?ld?"
    del w["items"][p["hold"]]
    p["hold"] = ""
    return message
