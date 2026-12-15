"""Modelden otomatik Ã¶lÃ§eklenen prosedÃ¼rel rig + CPU skinning.

Modelin bind-pose mesh'i korunur; omuz/kalÃ§a pivolarÄ± modele gÃ¶re hesaplanÄ±r,
her vertex bÃ¶lgesel aÄŸÄ±rlÄ±klarla kollara/bacaklara baÄŸlanÄ±r ve pozlar CPU'da uygulanÄ±r.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from .logging_manager import LogManager
from .wrappers._raylib import require

_LOG = LogManager.get()


def _smoothstep(edge0: float, edge1: float, x):
    if edge0 == edge1:
        return (x >= edge0).astype(np.float32)
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _rot_x(degrees: float):
    angle = np.radians(degrees)
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float32)


def _rot_z(degrees: float):
    angle = np.radians(degrees)
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)


class ProceduralRigModel:
    def __init__(self, path: str, surface, material) -> None:
        self._path = str(path)
        self._surface = surface
        self._material = material
        self._model = None
        self._meshes = []
        self.min_y = 0.0
        self.max_y = 1.8
        self._pivots = {}
        self._yaw_draw = 0.0

    def load(self) -> None:
        rl = require()
        self._model = rl.load_model(self._path)
        if not rl.is_model_valid(self._model):
            raise RuntimeError("model yuklenemedi: {0}".format(self._path))
        self._surface.apply_material_to(self._model, self._material)

        all_vertices = []
        for index in range(self._model.meshCount):
            mesh = self._model.meshes[index]
            count = int(mesh.vertexCount)
            if count <= 0:
                continue
            positions = self._read(mesh.vertices, count, 3)
            normals = self._read(mesh.normals, count, 3)
            if positions is None:
                continue
            entry = {
                "mesh": mesh,
                "rest": positions,
                "normals": normals,
                "side": np.where(positions[:, 0] >= 0.0, 1.0, -1.0),
            }
            self._meshes.append(entry)
            all_vertices.append(positions)

        if not all_vertices:
            raise RuntimeError("model vertex verisi yok")

        merged = np.concatenate(all_vertices, axis=0)
        self.min_y = float(merged[:, 1].min())
        self.max_y = float(merged[:, 1].max())
        height = max(0.001, self.max_y - self.min_y)
        cx = float((merged[:, 0].min() + merged[:, 0].max()) * 0.5)
        cz = float((merged[:, 2].min() + merged[:, 2].max()) * 0.5)

        hip_y = self.min_y + 0.47 * height
        hip_x = 0.07 * height
        max_ax = float(np.abs(merged[:, 0] - cx).max())
        arm_selector = np.abs(merged[:, 0] - cx) > 0.6 * max_ax
        if np.any(arm_selector):
            shoulder_y = float(np.median(merged[arm_selector, 1]))
            shoulder_z = float(np.median(merged[arm_selector, 2]))
            arm_y_min = float(merged[arm_selector, 1].min())
            arm_y_max = float(merged[arm_selector, 1].max())
        else:
            shoulder_y = self.min_y + 0.75 * height
            shoulder_z = cz
            arm_y_min = shoulder_y
            arm_y_max = shoulder_y
        shoulder_x = max(0.20 * height, 0.33 * max_ax)
        self._pivots = {
            "cx": cx,
            "cz": cz,
            "min_y": self.min_y,
            "shoulder_z": shoulder_z,
            "shoulder_y": shoulder_y,
            "arm_y_min": arm_y_min,
            "arm_y_max": arm_y_max,
            "shoulder_x": shoulder_x,
            "hip_y": hip_y,
            "hip_x": hip_x,
            "height": height,
        }

        for entry in self._meshes:
            positions = entry["rest"]
            x = positions[:, 0] - cx
            y = positions[:, 1]
            ax = np.abs(x)
            band = (y > arm_y_min - 0.04 * height) & (y < arm_y_max + 0.04 * height)
            arm_region = (ax > shoulder_x * 0.55) & band
            if int(arm_region.sum()) < 8:
                arm_weight = np.zeros(len(positions), dtype=np.float32)
            else:
                arm_weight = _smoothstep(shoulder_x * 0.55, shoulder_x * 1.05, ax) * band.astype(np.float32)
            leg_region = (y < hip_y - 0.02 * height) & (ax > 0.025 * height)
            leg_weight = leg_region.astype(np.float32)
            total = arm_weight + leg_weight
            factor = np.where(total > 1.0, 1.0 / np.maximum(total, 1e-6), 1.0)
            entry["arm_w"] = (arm_weight * factor)[:, None]
            entry["leg_w"] = (leg_weight * factor)[:, None]
            entry["rest_w"] = np.clip(1.0 - arm_weight - leg_weight, 0.0, 1.0)[:, None]

        _LOG.info(
            "ProceduralRig yuklendi: %.2f boy, %d mesh, omuz %.2f, kalca %.2f",
            height, len(self._meshes), shoulder_x, hip_x,
        )

    def pose(self, arm_left: float, arm_right: float, arm_lower: float,
             leg_left: float, leg_right: float, tilt: float = 0.0,
             reach_side: float = 0.0, reach_target=None,
             reach_amount: float = 0.0) -> None:
        if self._model is None:
            return
        rl = require()
        p = self._pivots
        cx, cz = p["cx"], p["cz"]
        height = p["height"]
        tilt_rot = _rot_x(tilt)
        tilt_pivot = np.array([cx, p["min_y"], cz], dtype=np.float32)

        arm_rots = {
            -1.0: _rot_x(arm_left) @ _rot_z(-arm_lower),
            1.0: _rot_x(arm_right) @ _rot_z(arm_lower),
        }
        leg_rots = {-1.0: _rot_x(leg_left), 1.0: _rot_x(leg_right)}

        arm_pivots = {
            -1.0: np.array([cx - p["shoulder_x"], p["shoulder_y"], p["shoulder_z"]], dtype=np.float32),
            1.0: np.array([cx + p["shoulder_x"], p["shoulder_y"], p["shoulder_z"]], dtype=np.float32),
        }
        hip_pivots = {
            -1.0: np.array([cx - p["hip_x"], p["hip_y"], cz], dtype=np.float32),
            1.0: np.array([cx + p["hip_x"], p["hip_y"], cz], dtype=np.float32),
        }

        for entry in self._meshes:
            rest = entry["rest"]
            side = entry["side"]
            positions = rest.copy()
            normals = entry["normals"].copy() if entry["normals"] is not None else None

            arm_result = rest.copy()
            leg_result = rest.copy()
            arm_normals = normals.copy() if normals is not None else None
            leg_normals = normals.copy() if normals is not None else None

            for sign in (-1.0, 1.0):
                mask = side == sign
                if not np.any(mask):
                    continue
                r_arm = arm_rots[sign]
                a_pivot = arm_pivots[sign]
                arm_result[mask] = (rest[mask] - a_pivot) @ r_arm.T + a_pivot
                r_leg = leg_rots[sign]
                h_pivot = hip_pivots[sign]
                leg_result[mask] = (rest[mask] - h_pivot) @ r_leg.T + h_pivot
                if arm_normals is not None:
                    arm_normals[mask] = normals[mask] @ r_arm.T
                    leg_normals[mask] = normals[mask] @ r_leg.T

            blended = (
                entry["arm_w"] * arm_result
                + entry["leg_w"] * leg_result
                + entry["rest_w"] * rest
            )

            if (
                reach_target is not None
                and reach_amount > 0.0
                and reach_side in (-1.0, 1.0)
            ):
                shoulder = arm_pivots[float(reach_side)]
                target = np.asarray(reach_target, dtype=np.float32)
                delta = target - shoulder
                distance = float(np.linalg.norm(delta))
                if distance > 1e-4:
                    direction = (delta / distance).astype(np.float32)
                    mask = side == reach_side
                    if np.any(mask):
                        weight = entry["arm_w"][:, 0] * float(reach_amount)
                        relative = blended - shoulder
                        projection = relative @ direction
                        target_projection = projection + (distance - projection) * weight
                        perpendicular = relative - np.outer(projection, direction)
                        perpendicular = perpendicular * (1.0 - 0.65 * weight)[:, None]
                        stretched = (
                            shoulder
                            + np.outer(target_projection, direction)
                            + perpendicular
                        )
                        blended = blended.copy()
                        blended[mask] = stretched[mask]

            if tilt != 0.0:
                blended = (blended - tilt_pivot) @ tilt_rot.T + tilt_pivot

            if normals is not None:
                blended_normals = (
                    entry["arm_w"] * arm_normals
                    + entry["leg_w"] * leg_normals
                    + entry["rest_w"] * normals
                )
                if tilt != 0.0:
                    blended_normals = blended_normals @ tilt_rot.T
                lengths = np.linalg.norm(blended_normals, axis=1, keepdims=True)
                blended_normals = blended_normals / np.maximum(lengths, 1e-6)

            mesh = entry["mesh"]
            self._upload(mesh, 0, blended)
            if normals is not None:
                self._upload(mesh, 2, blended_normals)

    def draw(self, position, scale: float, camera=None, axis=(0.0, 1.0, 0.0), angle: float = 0.0) -> None:
        rl = require()
        if camera is not None:
            self._surface.update(camera)
        self._surface.update_material(self._material)
        rl.draw_model_ex(
            self._model,
            rl.Vector3(float(position[0]), float(position[1]), float(position[2])),
            rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
            float(angle),
            rl.Vector3(float(scale), float(scale), float(scale)),
            rl.WHITE,
        )

    def unload(self) -> None:
        if self._model is not None:
            require().unload_model(self._model)
            self._model = None
        if self._material is not None and hasattr(self._material, "unload"):
            self._material.unload()
        _LOG.info("ProceduralRigModel.unload")

    @staticmethod
    def _read(pointer, count: int, components: int) -> Optional[np.ndarray]:
        if pointer is None or "NULL" in str(pointer):
            return None
        rl = require()
        buffer = rl.ffi.buffer(pointer, count * components * 4)
        return np.frombuffer(buffer, dtype=np.float32).reshape(count, components).copy()

    @staticmethod
    def _upload(mesh, index: int, array: np.ndarray) -> None:
        rl = require()
        data = np.ascontiguousarray(array, dtype=np.float32)
        rl.update_mesh_buffer(
            mesh, index, rl.ffi.cast("void *", data.ctypes.data), int(data.nbytes), 0
        )










