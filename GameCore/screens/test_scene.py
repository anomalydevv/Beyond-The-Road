"""Test sahnesi: FPS kontrolcÃ¼, V ile dÄ±ÅŸ (GTA benzeri) bakÄ±ÅŸ, animasyon inceleme."""

from __future__ import annotations

import math
from pathlib import Path

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.physics import add, cross, mul, normalize, sub
from AnomalyEngine.wrappers import Camera3D, Drawing, Input, PrimitiveFactory, Window

from GameCore import ui
from GameCore.character import Character, CharacterState
from GameCore.car_parts import CarParts
from GameCore.grabber import GrabInput, Grabber
from GameCore.props import PropField

_LOG = LogManager.get()

_FPS = "FPS"
_THIRD = "3. SAHIS"


class TestScene:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface = None
        self._ground = None
        self._ground_material = None
        self._character = None
        self._camera = None
        self._props = None
        self._car_parts = None
        self._grabber = None
        self._forward = (0.0, 0.0, -1.0)
        self._world_name = "Test Alani"
        self._yaw = 0.0
        self._pitch = -6.0
        self._mode = _FPS
        self._mouse_skip = 5
        self._fov = 50.0
        self._can_pick = False
        self._action = None

    def load(self) -> None:
        self._surface = SurfaceShader()
        self._surface.load()
        self._surface.set_fog((0.05, 0.055, 0.065), 0.0007)
        factory = PrimitiveFactory(self._surface)
        self._ground_material = Material(
            base_color=(26, 28, 34, 255), metallic=0.0, roughness=0.9
        )
        self._ground = factory.block(160.0, 0.2, 160.0, material=self._ground_material)
        self._character = Character(self._root, self._surface)
        self._camera = Camera3D((0.0, 2.2, 4.6), (0.0, 1.0, 0.0), fovy=50.0)
        self._props = PropField(self._surface)
        self._props.load()
        self._car_parts = CarParts(self._surface)
        self._car_parts.load(self._props)
        self._grabber = Grabber(self._surface)
        self._grabber.load()
        _LOG.info("TestScene yuklendi")

    def unload(self) -> None:
        if self._grabber is not None:
            self._grabber.unload()
            self._grabber = None
        if self._car_parts is not None:
            self._car_parts.unload()
            self._car_parts = None
        if self._props is not None:
            self._props.unload()
            self._props = None
        if self._character is not None:
            self._character.unload()
            self._character = None
        if self._ground is not None:
            self._ground.unload()
            self._ground = None
        if self._ground_material is not None:
            self._ground_material.unload()
            self._ground_material = None
        if self._surface is not None:
            self._surface.unload()
            self._surface = None

    def on_enter(self, world_name: str = "", reset: bool = True) -> None:
        self._world_name = world_name or "Test Alani"
        self._mode = _FPS
        self._yaw = 0.0
        self._pitch = -6.0
        self._mouse_skip = 5
        self._action = None
        if self._character is not None and reset:
            self._character.reset()
        Input.hide_cursor()

    def on_exit(self) -> None:
        Input.show_cursor()

    def update(self) -> None:
        if Input.escape_pressed():
            self._action = "back"
            return
        if Input.view_toggle_pressed():
            self._mode = _THIRD if self._mode == _FPS else _FPS

        delta_x, delta_y = Input.mouse_delta()
        delta_x = max(-60.0, min(60.0, delta_x))
        delta_y = max(-60.0, min(60.0, delta_y))
        holding = self._grabber is not None and self._grabber.held is not None
        manipulating = holding and (
            Input.secondary_click_down() or Input.middle_click_down()
        )
        if self._mouse_skip > 0:
            self._mouse_skip -= 1
        elif not manipulating:
            self._yaw = (self._yaw + delta_x * 0.12) % 360.0
            self._pitch = max(-60.0, min(60.0, self._pitch - delta_y * 0.12))

        axis_x, axis_z = Input.movement_axis()
        yaw_rad = math.radians(self._yaw)
        sin_y = math.sin(yaw_rad)
        cos_y = math.cos(yaw_rad)
        move_forward = -axis_z
        move_x = cos_y * axis_x + sin_y * move_forward
        move_z = sin_y * axis_x - cos_y * move_forward

        dt = Window.frame_time()
        if self._character is not None:
            if Input.ragdoll_pressed():
                if self._character.state is CharacterState.RAGDOLL:
                    self._character.revive()
                else:
                    self._character.trigger_ragdoll()
            self._character.update(dt, move_x, move_z, Input.run_down(), Input.jump_pressed())

        self._update_camera()
        if self._character is not None and self._props is not None and self._grabber is not None:
            self._update_grab(dt, (delta_x, delta_y))
            self._props.step(dt)

    def poll_action(self):
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        Drawing.clear(17, 20, 27)
        if self._character is None or self._camera is None:
            return

        self._camera.begin()
        self._ground.draw((0.0, -0.1, 0.0), 1.0, self._camera)
        for step in range(-60, 61, 4):
            Drawing.line_3d((float(step), 0.01, -60.0), (float(step), 0.01, 60.0), 66, 72, 84)
            Drawing.line_3d((-60.0, 0.01, float(step)), (60.0, 0.01, float(step)), 66, 72, 84)
        if self._car_parts is not None:
            self._car_parts.draw(self._camera)
        if self._props is not None:
            self._props.draw(self._camera)
        if self._mode == _THIRD:
            reach_target = None
            reach_amount = 0.0
            if self._grabber is not None and self._grabber.held is not None:
                reach_target = self._grabber.held.position
                reach_amount = 1.0
            self._character.draw(
                self._camera, reach_target=reach_target, reach_amount=reach_amount
            )
        elif self._grabber is not None:
            self._grabber.draw(self._camera)
        if (
            self._grabber is not None
            and self._grabber.attach_ready
            and self._grabber.held is not None
            and self._props is not None
        ):
            self._props.draw_preview(self._grabber.held, self._camera)
        self._camera.end()

        width, height = Window.screen_size()
        ui.draw_heading(self._world_name.upper(), 24, 20, 24, ui.WHITE)
        ui.text(
            "MOD: {0}   FPS: {1}".format(self._mode, Window.fps()),
            width - 260,
            22,
            15,
            ui.ACCENT,
        )
        status = "DURUM: " + self._character.state.value.upper()
        if self._grabber is not None and self._grabber.held is not None:
            status += "   TUTUYOR"
        ui.text(status, width - 300, 44, 15, ui.DIM)

        self._draw_crosshair(width, height)

        ui.text(
            "WASD hareket   SHIFT kos   SPACE zipla   R ragdoll   V dis bakis",
            24,
            height - 54,
            15,
            ui.MUTED,
        )
        ui.text(
            "F al/birak/firlat   F: yesil onizlemede TAK   RMB: objeyi gez   MMB: dondur   Tekerlek: uzak/yakin   TAB: dik   Z/RMB: zoom",
            24,
            height - 34,
            13,
            ui.MUTED,
        )

    def _draw_crosshair(self, width: int, height: int) -> None:
        holding = self._grabber is not None and self._grabber.held is not None
        attach = self._grabber is not None and self._grabber.attach_ready
        active = (self._can_pick and not holding) or attach
        if attach:
            red, green, blue = 80, 235, 120
        elif active:
            red, green, blue = 255, 150, 70
        else:
            red, green, blue = 235, 238, 242
        center_x = width // 2
        center_y = height // 2
        Drawing.line(center_x - 8, center_y, center_x - 3, center_y, red, green, blue, 210)
        Drawing.line(center_x + 3, center_y, center_x + 8, center_y, red, green, blue, 210)
        Drawing.line(center_x, center_y - 8, center_x, center_y - 3, red, green, blue, 210)
        Drawing.line(center_x, center_y + 3, center_x, center_y + 8, red, green, blue, 210)

        if attach:
            label = "[F] TAK"
            label_width = ui.measure(label, 14)
            ui.text(label, center_x - label_width // 2, center_y + 16, 14, (80, 235, 120))
        elif active:
            label = "[F] AL"
            label_width = ui.measure(label, 14)
            ui.text(label, center_x - label_width // 2, center_y + 16, 14, ui.ACCENT)

        if self._grabber is not None and self._grabber.charge > 0.0:
            bar_width, bar_height = 200, 12
            bar_x = center_x - bar_width // 2
            bar_y = height - 108
            Drawing.rectangle(bar_x, bar_y, bar_width, bar_height, 0, 0, 0, 165)
            Drawing.rect_outline(bar_x, bar_y, bar_width, bar_height, 1.0, 220, 60, 55, 200)
            fill = int((bar_width - 4) * self._grabber.charge)
            Drawing.rectangle(bar_x + 2, bar_y + 2, fill, bar_height - 4, 210, 45, 40, 235)
            caption = "FIRLATMA GUCU"
            caption_width = ui.measure(caption, 13)
            ui.text(caption, center_x - caption_width // 2, bar_y - 18, 13, ui.MUTED)

    def _update_grab(self, dt: float, mouse_delta) -> None:
        camera = self._camera.raw
        origin = (float(camera.position.x), float(camera.position.y), float(camera.position.z))
        look = (float(camera.target.x), float(camera.target.y), float(camera.target.z))
        forward = normalize(sub(look, origin))
        self._forward = forward
        up = (0.0, 1.0, 0.0)
        right = normalize(cross(forward, up))

        if self._mode == _FPS:
            arm_origin = add(add(origin, mul(right, 0.24)), (0.0, -0.32, 0.0))
        else:
            px, py, pz = self._character.position
            arm_origin = (px, py + 1.42, pz)

        data = GrabInput(
            grab_pressed=Input.grab_pressed(),
            grab_down=Input.grab_down(),
            grab_released=Input.grab_released(),
            equip_pressed=Input.equip_pressed(),
            move_down=Input.secondary_click_down(),
            rotate_down=Input.middle_click_down(),
            scroll=Input.scroll(),
            mouse_delta=mouse_delta,
            ray_origin=origin,
            forward=forward,
            right=right,
            up=up,
            arm_origin=arm_origin,
        )
        allow = self._character.state is not CharacterState.RAGDOLL
        self._grabber.update(dt, data, self._props, allow, can_grab=True)
        self._can_pick = (
            self._grabber.held is None
            and self._grabber.can_pick(self._props, origin, forward)
        )

    def _update_camera(self) -> None:
        px, py, pz = self._character.position
        ragdoll = self._character.state is CharacterState.RAGDOLL
        yaw_rad = math.radians(self._yaw)
        pitch_rad = math.radians(self._pitch)
        dir_x = math.sin(yaw_rad) * math.cos(pitch_rad)
        dir_y = math.sin(pitch_rad)
        dir_z = -math.cos(yaw_rad) * math.cos(pitch_rad)

        if self._mode == _FPS:
            eye_height = 0.32 if ragdoll else 1.62
            eye = (px, py + eye_height, pz)
            target = (eye[0] + dir_x * 10.0, eye[1] + dir_y * 10.0, eye[2] + dir_z * 10.0)
            self._camera.move_to(eye, target)
        else:
            target_height = 0.35 if ragdoll else 1.2
            target = (px, py + target_height, pz)
            distance = 3.4 if ragdoll else 4.2
            position = (
                target[0] - dir_x * distance,
                target[1] - dir_y * distance + 0.35,
                target[2] - dir_z * distance,
            )
            self._camera.move_to(position, target)

        held = self._grabber is not None and self._grabber.held is not None
        zooming = Input.zoom_down() or (not held and Input.secondary_click_down())
        target_fov = 28.0 if zooming else 50.0
        self._fov += (target_fov - self._fov) * 0.25
        self._camera.set_fov(self._fov)



