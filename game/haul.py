"""Bozkır tractor, detachable flatbed and fifth-wheel constraint."""

from math import atan2, cos, hypot, pi, sin

from .layout import (
    MODELS,
    SLOTS,
    cabin,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    obstacles,
    road,
    rotate,
    world,
)
from .mesh import BLACK, IRON, IVORY, ORANGE, PAINT, SILVER, WHITE, Geo

WINCH_HALF_WIDTH = 3.8
WINCH_NEAR = 7.1
WINCH_FAR = 18.0
KINGPIN = -3.18
FIFTH = 3.44
DECK = 1.336
CHROME = 247


def trailer(seed):
    z = -178.0
    x = road(z, seed) - 12
    return {"x": x, "y": ground(x, z, seed), "z": z, "a": 0.0, "tow": "", "pitch": 0.0, "spin": 0.0}


def transporter(seed):
    t = trailer(seed)
    x = t["x"] + 26
    t.update(x=x, y=ground(x, t["z"], seed), box=True, vehicle="", ramp=False)
    return t


def box(t):
    if t.get("box"):
        extra = 3.85 if t.get("ramp") else 0
        x, _, z = world(t, 0, 0, 0.76 + extra / 2)
        return x, z, 2.68, 8.66 + extra, t["a"]
    return t["x"], t["z"], 2.49, 7.14, t["a"]


def walkway(t, x, z):
    if not t.get("box"):
        return None
    u, v = rotate(x - t["x"], z - t["z"], -t["a"])
    if abs(u) > 0.98 or v < -2.89 or v > (9.35 if t["ramp"] else 4.71):
        return None
    return u, v


def deck_height(t, v, surface):
    top = t["y"] + DECK * cos(t["pitch"]) - min(v, 5.11) * sin(t["pitch"])
    return top + (surface - top) * clamp((v - 5.11) / 3.81, 0, 1)


def walking_block(t, x, z, walker):
    if not hit(x, z, box(t)):
        return False
    if not walker or not walkway(t, x, z):
        return True
    # Entry from outside is only possible at the low end of the ramp.
    if walkway(t, walker["x"], walker["z"]):
        return False
    return not t["ramp"] or walkway(t, x, z)[1] < 8.78


def pin_distance(c, t):
    x, _, z = world(c, 0, 0, FIFTH)
    u, _, v = world(t, 0, 0, KINGPIN)
    return hypot(x - u, z - v)


def follow(t, c):
    x, _, z = world(c, 0, 0, FIFTH)
    # Aim at the previous effective tandem axle. Project the kingpin back
    # onto the fifth wheel so reversing and cornering never stretch the hitch.
    ax, _, az = world(t, 0, 0, 2.32)
    a = atan2(x - ax, az - z)
    delta = atan2(sin(a - c["a"]), cos(a - c["a"]))
    a = c["a"] + clamp(delta, -0.77, 0.77)
    return x + KINGPIN * sin(a), z - KINGPIN * cos(a), a


def hitch(w, key):
    c = w["cars"][key]
    if c["model"] != "truck":
        return "Dorse için çekici gerekli"
    if abs(c["speed"]) > 0.38 or c["flip"]:
        return "Çekiciyi tamamen durdur"
    if c.get("trailer"):
        t = w["trailers"][c["trailer"]]
        t["tow"] = ""
        c["trailer"] = ""
        return "Dorse ayrıldı • destek ayakları indi"
    available = [(pin_distance(c, t), i) for i, t in w.get("trailers", {}).items() if not t["tow"]]
    if not available:
        return "Boş dorse yok"
    gap, i = min(available)
    t = w["trailers"][i]
    if gap > 1.42:
        return f"Dorse pimine geri yanaş • {gap:.1f} m"
    if cos(c["a"] - t["a"]) < 0.79:
        return "Dorseyle aynı yöne hizalan"
    if t.get("ramp"):
        return "Önce H ile rampayı kapat"
    if not move(w, t, c):
        return "Dorse çevresinde yeterli yer yok"
    c["trailer"] = i
    t["tow"] = key
    return "Dorse kilitlendi"


def move(w, t, c, exclude=None):
    x, z, a = follow(t, c)
    axles = rotate(0, 2.32, a)
    y = ground(x + axles[0], z + axles[1], w["seed"])
    blocks = list(obstacles(w, z))
    blocks.extend(
        carbox(o)
        for o in w["cars"].values()
        if o is not c and o is not exclude and not o.get("carrier") and dist(c, o) < 20
    )
    blocks.extend(box(other) for other in w["trailers"].values() if other is not t)
    for d in (-2.34, -1.14, 0, 1.14, 2.34, 3.87) if t.get("box") else (-2.34, -1.14, 0, 1.14, 2.34):
        u, v = rotate(0, d, a)
        if any(hit(x + u, z + v, b, 1.175) for b in blocks):
            return False
    dy = y - (c["y"] - FIFTH * sin(c["pitch"]))
    t["pitch"] = atan2(-dy, 2.32 - KINGPIN)
    t["spin"] = (t["spin"] - ((t["z"] - z) * cos(a) + (x - t["x"]) * sin(a)) / 0.45) % (2 * pi)
    riders = [
        (p, walkway(t, p["x"], p["z"]))
        for p in w["people"].values()
        if not p["car"] and not p.get("dead") and t.get("box")
    ]
    old_y = t["y"]
    t.update(x=x, y=y + sin(t["pitch"]) * 2.32, z=z, a=a)
    for rider, point in riders:
        if point:
            rider["x"], _, rider["z"] = world(t, point[0], 0, point[1])
            rider["y"] += t["y"] - old_y
    sync_vehicle(w, t)
    return True


def tractor(g, detail):
    from .vehicles import dashboard, upper

    B, C, R = g.box, g.chamfer, g.rod
    paint = PAINT["truck"]
    f, e, r = cabin("truck")
    h = MODELS["truck"][2] / 2
    upper(g, "truck")
    if detail:
        dashboard(g, "truck")
    # Crew cab, deep footwells, steel ladder chassis and ribbed tool chest.
    C(0, 0.617, -0.071, 2.148, 0.554, 3.161, 0.056, IRON)
    B(0, 0.903, -0.094, 2.17, 0.069, 3.12, 0x392D21, 241)
    B(0, 1.152, f + 0.052, 2.28, 0.719, 0.096, paint, 254)
    B(0, 1.148, e - 0.044, 2.34, 0.742, 0.115, paint, 254)
    B(0, 0.979, 1.789, 1.315, 0.382, 0.439, 0x33424A)
    B(0, 0.747, 0, 1.316, 0.139, 7.72, BLACK)
    C(0, 0.891, -h + 0.092, 2.409, 1.094, 0.213, 0.065, paint, 254)
    C(0, 0.894, -h - 0.03, 1.378, 0.978, 0.112, 0.034, BLACK)
    for j in range(12):
        B(0, 0.451 + 0.081 * j, -h - 0.086, 1.346, 0.031, 0.033, SILVER, CHROME)
    C(0, 0.981, -h - 0.132, 0.26, 0.132, 0.041, 0.013, 0x244043)
    g.lettering("B", 0, 0.983, -h - 0.157, 0.017, WHITE, True)
    C(0, 0.438, -h - 0.086, 2.54, 0.262, 0.238, 0.058, IRON, CHROME)
    B(0, 0.482, -h - 0.211, 2.424, 0.055, 0.031, SILVER, CHROME)
    C(0, 0.548, h - 0.108, 2.404, 0.181, 0.153, 0.037, IRON)
    for i in (-1, 1):
        B(0, 0.44 if i < 0 else 0.556, i * (h + 0.231 if i < 0 else h - 0.015), 0.512, 0.15, 0.029, IVORY)
        g.lettering(
            "BZ 630", 0, 0.44 if i < 0 else 0.556, i * (h + 0.25 if i < 0 else h + 0.003), 0.017, BLACK, i < 0
        )
        B(i * 0.491, 0.622, 0, 0.168, 0.286, 7.924, IRON)
        B(i * 0.749, 1.108, (f - h) / 2, 0.243, 0.664, h + f - 0.134, BLACK)
        C(i * 0.05 + i * 0.983, 1.293, (f - h) / 2, 0.407, 0.455, h + f, 0.056, paint, 254)
        B(i * 1.234, 1.316, (f - h) / 2, 0.035, 0.094, h + f - 0.044, IVORY)
        B(i * 1.234, 1.24, (f - h) / 2, 0.035, 0.02, h + f - 0.044, IVORY)
        B(i * 1.078, 0.822, -h + 0.36, 0.285, 0.597, 0.559, paint, 254)
        B(i * 0.942, 1.261, -h - 0.043, 0.557, 0.377, 0.088, BLACK)
        B(i * 0.949, 0.843, -h - 0.037, 0.398, 0.145, 0.066, 0xD68820)
        B(i * 1.161, 0.974, 1.196, 0.147, 1.084, 0.659, paint, 254)
        B(i * 1.231, 1.316, 1.196, 0.024, 0.094, 0.65, IVORY)
        B(i * 1.231, 1.24, 1.196, 0.024, 0.02, 0.65, IVORY)
        B(i * 1.114, 0.39, -0.153, 0.294, 0.12, 3.02, BLACK)
        for j in range(2):
            mid = f + 1.278 * (j + 0.5)
            B(i * 1.226, 0.367, mid, 0.288, 0.052, 1.167, SILVER, CHROME)
            B(i * 1.163, 0.905, mid, 0.109, 0.058, 1.2, IRON)
            for k in (-1, 0, 1):
                B(i * (1.222 + 0.055 * k), 0.396, mid, 0.023, 0.014, 1.091, BLACK)
        B(i * 1.148, 0.969, f + 1.278, 0.119, 1.121, 0.105, paint, 254)
        for j in (0, 1):
            z = SLOTS["truck"][f"wheel_{j * 2}"][2]
            R((i * 0.34, 0.49, z), (i * 1.112, 0.49, z), 0.102, IRON, 10)
            R((i * 0.973, 0.49, z), (i * 1.071, 0.49, z), 0.226, SILVER, 16, CHROME)
            for k in range(14):
                a = k * pi / 14
                b = (k + 1) * pi / 14

                def point(u, t, z=z, i=i):
                    return (i * u, 0.49 + 0.572 * sin(t), z + 0.572 * cos(t))

                g.face([point(0.813, a), point(1.296, a), point(1.296, b), point(0.813, b)], BLACK)
                R(point(1.293, a), point(1.293, b), 0.039, IRON if j else paint, 6, 254 if not j else 255)
            B(i * 1.051, 0.316, z + 0.553, 0.475, 0.395, 0.041, BLACK)
        R((i * 0.89, 0.672, 0.132), (i * 0.89, 0.672, 1.473), 0.298, 0x868F8F, 12, CHROME)
        for z in (0.289, 1.29):
            R((i * 0.89, 0.672, z), (i * 0.89, 0.672, z + 0.068), 0.311, BLACK, 12)
        R((i * 0.982, 0.587, 1.689), (i * 0.982, 3.71, 1.689), 0.091, IRON, 12, CHROME)
        R((i * 0.982, 0.976, 1.689), (i * 0.982, 2.48, 1.689), 0.125, SILVER, 12, CHROME)
        for z in (1.11, 2.32):
            B(i * 0.988, z, 1.58, 0.138, 0.066, 0.26, IRON)
        R((i * 0.982, 3.71, 1.689), (i * 0.982, 3.715, 1.689), 0.074, BLACK, 12)
        B(i * 0.862, 0.665, h - 0.083, 0.497, 0.257, 0.156, BLACK)
        for j, c, t in ((-1, 0xD6DACD, 232), (0, 0xB02219, 244), (1, ORANGE, 255)):
            B(i * (0.856 + j * 0.145), 0.674, h + 0.003, 0.129, 0.181, 0.035, c, t)
    # Filler neck sits outside the right-hand step.
    R((1.072, 0.817, 1.04), (1.254, 0.917, 1.04), 0.105, BLACK, 12)
    R((1.254, 0.917, 1.04), (1.281, 0.917, 1.04), 0.086, SILVER, 12, CHROME)
    B(1.293, 0.917, 1.04, 0.026, 0.044, 0.13, BLACK)
    R((0, 0.763, FIFTH), (0, 1.08, FIFTH), 0.279, IRON, 12)
    R((0, 1.079, FIFTH), (0, 1.188, FIFTH), 0.446, BLACK, 16)
    R((0, 1.186, FIFTH), (0, 1.192, FIFTH), 0.132, SILVER, 12, CHROME)
    C(0, r + 0.121, -0.04, 2.052, 0.19, 2.387, 0.082, paint, 254)
    for j in range(-3, 4):
        B(j * 0.291, r + 0.122, -1.216, 0.124, 0.064, 0.092, 0xEE9A28, 252)


def tyre(side, near):
    from .vehicles import component, road_wheel, scale

    g = (component if near else road_wheel)("van", "wheel_0" if side < 0 else "wheel_1")
    scale(g, 0.45 / 0.36)
    return g


def flatbed(towed):
    g = Geo()
    B, R = g.box, g.rod
    B(0, 1.247, 0, 2.496, 0.122, 7.126, IRON)
    for i in range(-6, 7):
        B(i * 0.191, 1.321, 0, 0.183, 0.03, 7.12, 0xA17C52, 242)
    for j in range(-4, 5):
        B(0, 1.138, j * 0.757, 2.234, 0.095, 0.138, IRON)
    for side in (-1, 1):
        B(side * 0.584, 1.016, 0.431, 0.115, 0.332, 5.88, BLACK)
        B(side * 1.238, 1.392, 0, 0.071, 0.178, 7.166, 0x287577)
        for j in range(-4, 5):
            B(side * 1.273, 1.376, j * 0.813, 0.034, 0.082, 0.379, IVORY if j % 2 else ORANGE, 250)
            B(side * 1.221, 1.601, j * 0.82, 0.066, 0.481, 0.074, IRON)
        B(side * 1.221, 1.856, 0, 0.069, 0.068, 7.134, SILVER, CHROME)
        B(side * 0.813, 0.875, -1.28, 0.171, 0.649, 0.196, IRON)
        if not towed:
            B(side * 0.813, 0.329, -1.28, 0.124, 0.62, 0.134, SILVER, CHROME)
            B(side * 0.813, 0.044, -1.28, 0.312, 0.088, 0.328, BLACK)
        B(side * 0.913, 0.922, 3.395, 0.523, 0.412, 0.055, BLACK)
        B(side * 0.927, 1.047, 3.443, 0.376, 0.122, 0.043, 0xBD2317, 244)
        B(side * 1.072, 1.718, -3.523, 0.077, 0.809, 0.098, IRON)
    for z in (1.744, 2.869):
        R((-1.119, 0.45, z), (1.119, 0.45, z), 0.084, IRON)
    for h in (1.423, 1.622, 1.821, 2.02):
        B(0, h, -3.523, 2.391, 0.166, 0.084, 0x286D71)
    R((0, 1.058, KINGPIN), (0, 1.198, KINGPIN), 0.076, SILVER, 10, CHROME)
    B(0, 0.535, 3.438, 2.26, 0.141, 0.131, IRON)
    B(0, 0.554, 3.518, 0.508, 0.134, 0.037, IVORY)
    g.lettering("DR 180", 0, 0.554, 3.543, 0.017, BLACK)
    return g


def sync_vehicle(w, t):
    c = w["cars"].get(t.get("vehicle"))
    if c:
        y, z = rotate(DECK + 0.055, 0.86, t["pitch"])
        x, y, z = world(t, 0, y, z)
        c.update(x=x, y=y, z=z, a=t["a"], pitch=t["pitch"], roll=0, speed=0, side=0, rise=0)


def loading_area(w, p):
    for key, t in w["trailers"].items():
        if t.get("box"):
            u, v = rotate(p["x"] - t["x"], p["z"] - t["z"], -t["a"])
            if abs(u) < WINCH_HALF_WIDTH + 2 and 2.5 < v < WINCH_FAR + 2:
                return key, t
    return None


def loading_offset(t, c):
    return rotate(c["x"] - t["x"], c["z"] - t["z"], -t["a"])


def in_range(t, c):
    u, v = loading_offset(t, c)
    return (
        c["model"] != "truck"
        and not c.get("carrier")
        and abs(u) <= WINCH_HALF_WIDTH
        and WINCH_NEAR <= v <= WINCH_FAR
    )


def driver_tip(w, c, key):
    if c["model"] == "truck" or abs(c["speed"]) > 10:
        return ""
    area = loading_area(w, c)
    if not area:
        return ""
    t = area[1]
    if t["vehicle"]:
        return "Dorse dolu"
    u, v = loading_offset(t, c)
    if v < WINCH_NEAR:
        return f"Dorseden {WINCH_NEAR + 0.1 - v:.1f} m uzaklaş"
    if v > WINCH_FAR:
        return "Biraz daha yaklaş"
    if abs(u) > WINCH_HALF_WIDTH:
        return f"Rampaya doğru {abs(u) - WINCH_HALF_WIDTH + 0.1:.1f} m yanaş"
    if abs(c["speed"]) > 0.45 or abs(c["side"]) > 0.5:
        return "Vinç menzilindesin • Dur"
    return key + "  Otomatik yükle"


def cargo_action(w, p, winch):
    driver = p["car"]
    if driver and (not winch or p["seat"] != "seat_0"):
        return "Vinci sürücü kullanabilir"
    area = loading_area(w, w["cars"][driver] if driver else p)
    if not area:
        return "Beyaz dorsenin arkasına yaklaş"
    key, t = area
    if t["tow"] and abs(w["cars"][t["tow"]]["speed"]) > 0.1:
        return "Önce çekiciyi durdur"
    occupants = [
        point
        for q in w["people"].values()
        if not q.get("dead") and not q["car"]
        if (point := walkway(t, q["x"], q["z"]))
    ]
    if winch and occupants:
        return "Vinç için dorsenin içini ve rampayı boşalt"
    if not winch and t["ramp"]:
        if any(v > 4.71 for _, v in occupants):
            return "Rampada biri var"
        t["ramp"] = False
        return "Rampa kapandı"

    loading = winch and not t["vehicle"]
    if driver and not loading:
        return "Dorse dolu • İndirmek için araçtan in"
    if loading:
        options = [i for i, c in w["cars"].items() if in_range(t, c)]
        if driver:
            if driver not in options:
                return "Otomobili beyaz dorsenin arkasına getir"
            i = driver
        else:
            if not options:
                return "Otomobili rampanın arkasına getir"
            if len(options) > 1:
                return "Yüklenecek aracın sürücü koltuğundan vinci kullan"
            i = options[0]
        c = w["cars"][i]
        if c["flip"] or abs(c["speed"]) > 0.45 or abs(c["side"]) > 0.5:
            return "Aracı düzelt ve durdur"
        if any(i in (q["car"], q.get("cabin")) and (not driver or q is not p) for q in w["people"].values()):
            return "Önce herkes araçtan insin"
        u, v = loading_offset(t, c)
    elif winch:
        i = t["vehicle"]
        c = w["cars"][i]
        u, v = 0.0, 12.65
    else:
        i = None
        u, v = 0.0, 7.8

    # Check the approach as well as the full ramp swing, also for offset approaches.
    blocks = list(obstacles(w, t["z"] + cos(t["a"]) * v))
    blocks.extend(box(o) for o in w["trailers"].values() if o is not t)
    cars = [carbox(o) for j, o in w["cars"].items() if j != i and not o.get("carrier")]
    people = [q for q in w["people"].values() if not q.get("dead") and not q["car"]]
    start = 5.6 if winch else 6.32
    centre_at = min(8.85, (v + start) / 2)
    for j in range(21):
        depth = start + (v - start) * j / 20
        lateral = u * clamp((depth - centre_at) / (v - centre_at), 0, 1)
        x, _, z = world(t, lateral, 0, depth)
        if any(hit(x, z, b, 1.24) for b in blocks):
            return "Yükleme alanı kapalı"
        if any(hit(x, z, b, 1.24) for b in cars):
            return "Rampanın arkasını boşalt"
        if any(hypot(x - q["x"], z - q["z"]) < 1.53 for q in people):
            return "Rampanın yanına geç" if not winch else "Yükleme alanında biri var"
    if not winch:
        t["ramp"] = True
        return "Rampa indi • Vinç hazır"
    if not loading:
        x, _, z = world(t, 0, 0, v)
        dest = (x, z, *MODELS[c["model"]][1:3], t["a"])
        if any(hit(q["x"], q["z"], dest) for q in people):
            return "İndirme alanında biri var"
        for d in (-1, 0, 1):
            dx, dz = rotate(0, d * (dest[3] - dest[2]) * 0.5, t["a"])
            if any(hit(x + dx, z + dz, b, dest[2] * 0.52) for b in blocks + cars):
                return "İndirme alanı dolu"
        c.update(x=x, y=ground(x, z, w["seed"]), z=z, pitch=0, carrier="")
        t.update(vehicle="", payload=0, ramp=True)
        return "Araç indirildi"

    if driver:
        for side in (-2.23, 2.23, -3.1, 3.1):
            x, _, z = world(t, side, 0, 5.97)
            if any(hit(x, z, b, 0.44) for b in blocks + cars):
                continue
            if any(hypot(x - q["x"], z - q["z"]) < 0.78 for q in people):
                continue
            p.update(
                x=x, y=ground(x, z, w["seed"]), z=z, car="", seat="", height=1.65, drag_car=None, look=0.0
            )
            break
        else:
            return "Rampanın yanında inmek için yer yok"
    t.update(vehicle=i, payload=MODELS[c["model"]][3], ramp=not bool(driver))
    c.update(
        carrier=key,
        gear=0,
        turn=0,
        open={},
        hinges={},
        running=False,
        lights=False,
        brake=False,
        handbrake=False,
        slide=0.0,
        boost=False,
        rpm=0.0,
        travel=[0.0] * 4,
    )
    sync_vehicle(w, t)
    return "Araç sabitlendi • Rampa kapandı" if driver else "Araç sabitlendi • Rampayı kapat"


def enclosed(towed, loaded):
    g = flatbed(towed)
    B = g.box
    B(0, 1.24, 4.31, 2.58, 0.18, 1.56, IRON)
    B(0, DECK - 0.02, 4.31, 2.55, 0.04, 1.56, 0xA17C52, 242)
    B(0, 2.72, -3.52, 2.62, 2.78, 0.09, 0xF4F4EF)
    B(0, 4.115, 0.76, 2.66, 0.10, 8.65, 0xF8F7F1)
    for side in (-1, 1):
        x = 1.303 * side
        B(x, 2.7, 0.76, 0.06, 2.75, 8.6, 0xF5F5F0)
        for j in range(35):
            B(x + side * 0.036, 2.77, -3.45 + j * 0.248, 0.019, 2.46, 0.035, 0xDFE1DF)
        for h in (1.36, 4.05):
            B(x, h, 0.76, 0.109, 0.1, 8.65, SILVER, CHROME)
        for j in range(14):
            B(x + side * 0.062, 1.39, -3.13 + 0.6 * j, 0.012, 0.052, 0.52, 0xD33D23 if j % 2 else IVORY, 250)
        for z in (-3.51, 5.03):
            B(x, 2.74, z, 0.133, 2.81, 0.13, IRON)
        B(side * 0.98, 1.18, 5.094, 0.42, 0.114, 0.055, 0xA71812, 244)
    # Timber pallets stow upright against the headboard when carrying a car.
    for j in range(2):
        x = (j - 0.5) * 1.14
        for k in range(3):
            B(x + 0.45 * (k - 1), DECK + 0.58, -3.28, 0.09, 1.16, 0.1, 0x96603A, 242)
        for k in range(8):
            B(x, DECK + 0.08 + k * 0.144, -3.21, 1.06, 0.116, 0.035, 0xCA955C, 242)
    if loaded:
        for z in (-0.72, 2.38):
            B(0, DECK + 0.027, z, 2.32, 0.045, 0.12, ORANGE)
    return g


def ramp(opened):
    g = Geo()
    length = 4.04 if opened else 2.72
    for j in range(2):
        x = (j - 0.5) * 1.26
        g.box(x, 0, length / 2, 1.25, 0.075, length, 0xEDEDE5)
        for k in range(14):
            g.box(x, 0.048, (k + 0.5) * length / 14, 1.23, 0.026, 0.069, IRON)
        g.box(x, -0.066, length / 2, 0.038, 0.064, length, SILVER, CHROME)
        g.box(x, -0.09, length * 0.22, 0.42, 0.052, 0.054, BLACK)
    return g
