"""Stilize, pÃ¼rÃ¼zsÃ¼z bir yol gezgini karakteri Ã¼retir (assets/models/character.obj).

Blender gerektirmez: analitik normalli elipsoid/kapsÃ¼l/torus yÃ¼zeylerinden Ã¼retir.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "models" / "character.obj"

_VERTS = []
_NORMALS = []
_FACES = []


def _add(positions, normals, faces):
    base = len(_VERTS)
    _VERTS.extend(positions)
    _NORMALS.extend(normals)
    for a, b, c in faces:
        _FACES.append((a + base, b + base, c + base))


def ellipsoid(center, radii, rings=24, segments=32, theta_start=0.0, theta_end=math.pi):
    cx, cy, cz = center
    rx, ry, rz = radii
    positions = []
    normals = []
    for i in range(rings + 1):
        theta = theta_start + (theta_end - theta_start) * (i / rings)
        for j in range(segments):
            phi = math.tau * (j / segments)
            x = cx + rx * math.sin(theta) * math.cos(phi)
            y = cy + ry * math.cos(theta)
            z = cz + rz * math.sin(theta) * math.sin(phi)
            positions.append((x, y, z))
            nx = (x - cx) / (rx * rx)
            ny = (y - cy) / (ry * ry)
            nz = (z - cz) / (rz * rz)
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            normals.append((nx / length, ny / length, nz / length))
    faces = []
    for i in range(rings):
        for j in range(segments):
            a = i * segments + j
            b = i * segments + (j + 1) % segments
            c = (i + 1) * segments + j
            d = (i + 1) * segments + (j + 1) % segments
            faces.append((a, c, b))
            faces.append((b, c, d))
    _add(positions, normals, faces)


def _basis(axis):
    axis = np.array(axis, dtype=float)
    axis /= np.linalg.norm(axis)
    helper = np.array([0.0, 1.0, 0.0])
    if abs(np.dot(axis, helper)) > 0.9:
        helper = np.array([1.0, 0.0, 0.0])
    u = np.cross(axis, helper)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    return axis, u, v


def capsule(p1, p2, r1, r2, segments=24, cap_rings=6, cap_start=True, cap_end=True):
    p1 = np.array(p1, dtype=float)
    p2 = np.array(p2, dtype=float)
    axis, u, v = _basis(p2 - p1)
    length = np.linalg.norm(p2 - p1)

    positions = []
    normals = []

    for t, radius in ((0.0, r1), (1.0, r2)):
        center = p1 + axis * (length * t)
        for j in range(segments):
            angle = math.tau * j / segments
            radial = math.cos(angle) * u + math.sin(angle) * v
            positions.append(tuple(center + radial * radius))
            normals.append(tuple(radial))

    faces = []
    for j in range(segments):
        a = j
        b = (j + 1) % segments
        c = segments + j
        d = segments + (j + 1) % segments
        faces.append((a, c, b))
        faces.append((b, c, d))

    if cap_start:
        rows = []
        for k in range(1, cap_rings + 1):
            alpha = (math.pi / 2) * (k / cap_rings)
            ring_center = p1 - axis * (math.sin(alpha) * r1)
            radius = math.cos(alpha) * r1
            base_index = len(positions)
            for j in range(segments):
                angle = math.tau * j / segments
                radial = math.cos(angle) * u + math.sin(angle) * v
                positions.append(tuple(ring_center + radial * radius))
                normals.append(tuple(radial * math.cos(alpha) - axis * math.sin(alpha)))
            rows.append(base_index)
        for j in range(segments):
            a = 0 + j
            b = 0 + (j + 1) % segments
            c = rows[0] + j
            d = rows[0] + (j + 1) % segments
            faces.append((a, b, c))
            faces.append((b, d, c))
        for k in range(len(rows) - 1):
            a_row = rows[k]
            b_row = rows[k + 1]
            for j in range(segments):
                a = a_row + j
                b = a_row + (j + 1) % segments
                c = b_row + j
                d = b_row + (j + 1) % segments
                faces.append((a, b, c))
                faces.append((b, d, c))

    if cap_end:
        rows = []
        for k in range(1, cap_rings + 1):
            alpha = (math.pi / 2) * (k / cap_rings)
            ring_center = p2 + axis * (math.sin(alpha) * r2)
            radius = math.cos(alpha) * r2
            base_index = len(positions)
            for j in range(segments):
                angle = math.tau * j / segments
                radial = math.cos(angle) * u + math.sin(angle) * v
                positions.append(tuple(ring_center + radial * radius))
                normals.append(tuple(radial * math.cos(alpha) + axis * math.sin(alpha)))
            rows.append(base_index)
        for j in range(segments):
            a = segments + j
            b = segments + (j + 1) % segments
            c = rows[0] + j
            d = rows[0] + (j + 1) % segments
            faces.append((a, c, b))
            faces.append((b, c, d))
        for k in range(len(rows) - 1):
            a_row = rows[k]
            b_row = rows[k + 1]
            for j in range(segments):
                a = a_row + j
                b = a_row + (j + 1) % segments
                c = b_row + j
                d = b_row + (j + 1) % segments
                faces.append((a, c, b))
                faces.append((b, c, d))

    _add(positions, normals, faces)

def torus(center, major_radius, minor_radius, major_segments=48, minor_segments=16):
    cx, cy, cz = center
    positions = []
    normals = []
    for i in range(major_segments):
        u_angle = math.tau * i / major_segments
        for j in range(minor_segments):
            v_angle = math.tau * j / minor_segments
            radial = math.cos(u_angle)
            side = math.sin(u_angle)
            nx = math.cos(v_angle) * radial
            ny = math.sin(v_angle)
            nz = math.cos(v_angle) * side
            px = cx + (major_radius + minor_radius * math.cos(v_angle)) * radial
            py = cy + minor_radius * math.sin(v_angle)
            pz = cz + (major_radius + minor_radius * math.cos(v_angle)) * side
            positions.append((px, py, pz))
            normals.append((nx, ny, nz))
    faces = []
    for i in range(major_segments):
        for j in range(minor_segments):
            a = i * minor_segments + j
            b = i * minor_segments + (j + 1) % minor_segments
            c = ((i + 1) % major_segments) * minor_segments + j
            d = ((i + 1) % major_segments) * minor_segments + (j + 1) % minor_segments
            faces.append((a, c, b))
            faces.append((b, c, d))
    _add(positions, normals, faces)


def build():
    # single smooth torso (Y is up, +Z is front)
    ellipsoid((0.0, 1.04, 0.0), (0.185, 0.27, 0.14), rings=30, segments=40)
    # neck + head
    capsule((0.0, 1.33, 0.0), (0.0, 1.42, 0.0), 0.05, 0.05, segments=20, cap_rings=4, cap_start=False, cap_end=False)
    ellipsoid((0.0, 1.5, 0.0), (0.13, 0.142, 0.132), rings=24, segments=32)
    # scarf collar + tail
    torus((0.0, 1.32, 0.0), 0.085, 0.045, major_segments=44, minor_segments=16)
    capsule((0.05, 1.3, 0.13), (0.08, 1.02, 0.15), 0.035, 0.022, segments=18, cap_rings=4)
    # arms: tek parca kapsul, dirsek izi yok
    for side in (-1, 1):
        shoulder = (side * 0.12, 1.16, 0.0)
        wrist = (side * 0.235, 0.77, 0.08)
        capsule(shoulder, wrist, 0.058, 0.042, segments=24, cap_rings=5, cap_start=False, cap_end=False)
        ellipsoid((side * 0.242, 0.74, 0.1), (0.05, 0.062, 0.07), rings=16, segments=24)
    # legs: tek parca kapsul, diz izi yok
    for side in (-1, 1):
        hip = (side * 0.08, 0.98, 0.0)
        ankle = (side * 0.095, 0.1, 0.0)
        capsule(hip, ankle, 0.075, 0.05, segments=24, cap_rings=5, cap_start=False, cap_end=False)
        ellipsoid((side * 0.095, 0.07, 0.0), (0.07, 0.06, 0.15), rings=18, segments=26)

def write_obj():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Beyond The Road - stylized wanderer (procedural)", "o Wanderer"]
    for x, y, z in _VERTS:
        lines.append("v {:.5f} {:.5f} {:.5f}".format(x, y, z))
    for x, y, z in _NORMALS:
        lines.append("vn {:.5f} {:.5f} {:.5f}".format(x, y, z))
    for a, b, c in _FACES:
        lines.append("f {0}//{0} {1}//{1} {2}//{2}".format(a + 1, b + 1, c + 1))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT, "verts", len(_VERTS), "faces", len(_FACES))


if __name__ == "__main__":
    build()
    write_obj()




