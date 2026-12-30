"""Original hard-surface mesh library. The same triangles feed Blender and PyRay."""

import itertools
from array import array
from math import cos, hypot, pi, sin

SEAL = 0x151A1E
IRON = 0x384349
BLACK = 0x20272B
RUBBER = 0x242327
SILVER = 0xB6B7AE
IVORY = 0xF2EBD8
ORANGE = 0xE96522
GOLD = 0xFFB83B
TEAL = 0x236265
GLASS = 0x82BBC3
WHITE = 0xFFF7D9
PAINT = {
    "bike": 0xF53924,
    "sport": 0xE63918,
    "poyraz": 0x10BDBB,
    "truck": 0x29829A,
    "sedan": 0xD9552D,
    "wagon": 0x39979B,
    "van": 0xE5A632,
    "pickup": 0x819C67,
}


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    n = hypot(*v) or 1
    return tuple(i / n for i in v)


def color(c, tag=255):
    return (c >> 16, (c >> 8) & 255, c & 255, tag)


class Geo:
    def __init__(self):
        self.v = array("f")
        self.n = array("f")
        self.c = bytearray()

    def face(self, points, c, t=255):
        a, b, d = points[:3]
        n = unit(cross(sub(b, a), sub(d, a)))
        k = color(c, t)
        for i in range(2, len(points)):
            self.v.extend(a + points[i - 1] + points[i])
        count = (len(points) - 2) * 3
        self.n.extend(n * count)
        self.c.extend(k * count)

    def bridge(self, a, b, c, t=255, caps=True):
        for i in range(len(a)):
            self.face((a[i - 1], a[i], b[i], b[i - 1]), c, t)
        if caps:
            self.face(a[::-1], c, t)
            self.face(b, c, t)

    def box(self, x, y, z, w, h, d, c, t=255, a=0):
        u, v = cos(a) * w / 2, sin(a) * w / 2
        s, l = -sin(a) * d / 2, cos(a) * d / 2

        def layer(j):
            return [
                (x + i * u + k * s, j, z + i * v + k * l) for i, k in ((-1, -1), (-1, 1), (1, 1), (1, -1))
            ]

        self.bridge(layer(y - h / 2), layer(y + h / 2), c, t)

    def rod(self, p, q, r, c, n=8, t=255, r2=None):
        vec = unit(sub(q, p))
        u = unit(cross(vec, (0, 1, 0) if abs(vec[1]) < 0.9 else (1, 0, 0)))
        v = cross(vec, u)
        ring = [
            tuple(cos(i * 2 * pi / n) * a + sin(i * 2 * pi / n) * b for a, b in zip(u, v)) for i in range(n)
        ]

        def end(o, d):
            return [tuple(x + k * d for x, k in zip(o, j)) for j in ring]

        self.bridge(end(p, r), end(q, r if r2 is None else r2), c, t)

    def chamfer(self, x, y, z, w, h, d, bevel, c, t=255):
        # Eight corner cuts, plus a narrow bevel around the top and bottom.
        levels = []
        b = min(w * 0.24, d * 0.24, h * 0.4, bevel)
        for level, edge in ((-h / 2, b), (-h / 2 + b, 0), (h / 2 - b, 0), (h / 2, b)):
            u, v = w / 2 - edge, d / 2 - edge
            a = b - 0.62 * edge
            levels.append(
                [
                    (x + dx, y + level, z + dz)
                    for dx, dz in (
                        (-u, -v + a),
                        (-u, v - a),
                        (-u + a, v),
                        (u - a, v),
                        (u, v - a),
                        (u, -v + a),
                        (u - a, -v),
                        (-u + a, -v),
                    )
                ]
            )
        for i in range(3):
            self.bridge(levels[i], levels[i + 1], c, t, False)
        self.face(levels[0][::-1], c, t)
        self.face(levels[3], c, t)

    def cable(self, points, radius, c, n=6, t=255):
        for a, b in itertools.pairwise(points):
            self.rod(a, b, radius, c, n, t)

    def lettering(self, txt, x, y, z, size, c, back=False, tag=255):
        # Flush lettering uses a single quad per continuous stroke.
        sign = -1 if back else 1
        for i, ch in enumerate(txt):
            for j, line in enumerate(GLYPHS.get(ch, "")):
                bits = f"{int(line):03b}"
                for k in range(3):
                    if bits[k] == "0" or (k and bits[k - 1] == "1"):
                        continue
                    stop = (bits + "0").index("0", k)
                    left = x + sign * (i * 4 + k - len(txt) * 2 + 0.5) * size
                    right = left + sign * (stop - k) * size
                    bottom = y + (1.5 - j) * size
                    self.face(
                        [
                            (left, bottom, z),
                            (right, bottom, z),
                            (right, bottom + size, z),
                            (left, bottom + size, z),
                        ],
                        c,
                        tag,
                    )

    def word(self, txt, x, y, z, size, c, back=False):
        for i, ch in enumerate(txt):
            for j, line in enumerate(GLYPHS.get(ch, "")):
                for k in range(3):
                    if int(line) & (4 >> k):
                        self.box(
                            x + (i * 4 + k) * size * (-1 if back else 1),
                            y - j * size,
                            z,
                            size * 1.02,
                            size * 1.02,
                            0.018,
                            c,
                        )


GLYPHS = {
    "A": "25755",
    "B": "65656",
    "C": "34443",
    "D": "65556",
    "E": "74647",
    "F": "74644",
    "G": "34553",
    "H": "55755",
    "I": "72227",
    "J": "11152",
    "K": "55655",
    "L": "44447",
    "M": "57755",
    "N": "57555",
    "O": "25552",
    "P": "65644",
    "Q": "25231",
    "R": "65655",
    "S": "74317",
    "T": "72222",
    "U": "55557",
    "V": "55552",
    "W": "55775",
    "X": "55255",
    "Y": "55222",
    "Z": "71247",
}
GLYPHS.update(
    {
        "0": "75557",
        "1": "26227",
        "2": "71747",
        "3": "71717",
        "4": "55711",
        "5": "74717",
        "6": "74757",
        "7": "71111",
        "8": "75757",
        "9": "75717",
        "-": "00700",
    }
)
