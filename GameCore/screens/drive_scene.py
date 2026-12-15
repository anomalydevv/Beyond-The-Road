"""Surus sahnesi: col dunyasi + baslangic alani + araba/etkilesim entegrasyonu.

Bilesenler:
- `ChunkManager`: sonsuz col zemini/yol/kaktus/direk (seed'li).
- `StartArea`: ev, garaj, avlu ve parca yerlesimi.
- `PropField`: tek fizik dunyasi (kupler kapali; garaj tabani statik destek).
- `CarParts`: gorsel sase + sokulebilir parcalar.
- `Grabber`: F ile esya tasima (TLD semasi).
- `Dragger` + `FuelSystem`: sol tikla mentese/kapak ve yakit aktarimi.
- `Character`: prosedurel rig; zemin yuksekligi chunk'tan gelir.

Sahne yalnizca entegrasyonu yonetir; is mantigi alt modullerde kalir.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.net import GameClient, GameServer, Loopback
from AnomalyEngine.physics import (
    AABB,
    RigidBody,
    add,
    clamp,
    cross,
    mul,
    normalize,
    quat_rotate,
    sub,
)
from AnomalyEngine.wrappers import Camera3D, Drawing, Input, PrimitiveFactory, Window

from GameCore import ui
from GameCore.character import Character, CharacterState
from GameCore.car_parts import CarParts
from GameCore.drive_control import DriveControl
from GameCore.grabber import GrabInput, Grabber
from GameCore.interact import CAP_PART_ID, Dragger, push_hinges
from GameCore.interact.provider import CompositeHingeProvider
from GameCore.props import Piece, PropField
from GameCore.seating import Seating
from GameCore.structures.house_doors import HouseDoors
from GameCore.structures.start_area import StartArea
from GameCore.vehicle import Vehicle
from GameCore.world import ChunkManager, Sky
from GameCore.world_store import WorldStore

_LOG = LogManager.get()

_FPS = "FPS"
_THIRD = "3. SAHIS"
_DEFAULT_SEED = 1337
#: Mentese taramasi: FPS icin 0.15 m ornekleme, 3.4 m erisim.
_RAY_STEP = 0.15
_RAY_REACH = 3.4
#: Otururken kamera modlari (V ile dongu).
_CAM_COCKPIT = "COCKPIT"
_CAM_HOOD = "HOOD"
_CAM_CHASE = "CHASE"
_SEAT_CAMS = (_CAM_COCKPIT, _CAM_HOOD, _CAM_CHASE)
_SEAT_CAM_LABELS = {
    _CAM_COCKPIT: "ARABA ICI",
    _CAM_HOOD: "KAPUT",
    _CAM_CHASE: "TAKIP",
}
#: Arac yerel uzayinda kamera goz noktalari (surucu x=-0.42, yolcu x=+0.42).
_COCKPIT_EYE = (-0.42, 1.33, 0.06)
_PASSENGER_EYE = (0.42, 1.33, 0.06)
_HOOD_EYE = (0.0, 1.36, 1.10)


class DriveScene:
    """Col baslangic sahnesi: dunya, araba, tutma ve yakit etkilesimi."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface = None
        self._character: Optional[Character] = None
        self._camera: Optional[Camera3D] = None
        self._grabber: Optional[Grabber] = None
        self._chunk_manager: Optional[ChunkManager] = None
        self._start_area: Optional[StartArea] = None
        self._props: Optional[PropField] = None
        self._server: Optional[GameServer] = None
        self._client: Optional[GameClient] = None
        self._loopback: Optional[Loopback] = None
        self._car_parts: Optional[CarParts] = None
        self._vehicle: Optional[Vehicle] = None
        self._vehicles = []
        self._drive_control = DriveControl()
        self._seat_cam = _CAM_COCKPIT
        self._look_yaw = 0.0
        self._look_pitch = 0.0
        self._car_box_index = -1
        self._car_collision_world = None
        self._seating: Optional[Seating] = None
        self._aimed_seat = None
        self._house_doors: Optional[HouseDoors] = None
        self._hinge_provider: Optional[CompositeHingeProvider] = None
        self._colliders = None
        self._dragger: Optional[Dragger] = None
        self._fuel = None
        self._fuel_can = None
        self._aimed_vehicle: Optional[Vehicle] = None
        self._seed = _DEFAULT_SEED
        self._world_name = "Col Baslangici"
        self._yaw = -62.0
        self._pitch = -5.0
        self._mode = _FPS
        self._mouse_skip = 5
        self._fov = 50.0
        self._can_pick = False
        self._action = None

    # -- yasam dongusu -------------------------------------------------

    def load(self) -> None:
        self._surface = SurfaceShader()
        self._surface.load()
        Sky().apply(self._surface)
        self._character = Character(self._root, self._surface)
        self._camera = Camera3D((0.0, 2.2, 4.6), (0.0, 1.0, 0.0), fovy=50.0)
        self._grabber = Grabber(self._surface)
        self._grabber.load()
        self._build_world(_DEFAULT_SEED)
        _LOG.info("DriveScene yuklendi")

    def unload(self) -> None:
        self._dispose_world()
        if self._grabber is not None:
            self._grabber.unload()
            self._grabber = None
        if self._character is not None:
            self._character.unload()
            self._character = None
        if self._surface is not None:
            self._surface.unload()
            self._surface = None
        _LOG.info("DriveScene kaldirildi")

    def on_enter(self, world_name: str = "", reset: bool = True) -> None:
        seed = self._resolve_seed(world_name)
        if not self._world_ready() or seed != self._seed:
            self._dispose_world()
            self._build_world(seed)
        self._world_name = world_name or "Col Baslangici"
        self._mode = _FPS
        self._yaw = -62.0
        self._pitch = -5.0
        self._seat_cam = _CAM_COCKPIT
        self._look_yaw = 0.0
        self._look_pitch = 0.0
        self._mouse_skip = 5
        self._action = None
        self._drive_control.reset()
        if self._dragger is not None:
            self._dragger.release()
        if self._seating is not None and self._seating.is_seated:
            self._seating.exit()
        self._aimed_seat = None
        if reset:
            self._place_character(self._start_area.player_spawn)
        Input.hide_cursor()

    def on_exit(self) -> None:
        if self._dragger is not None:
            self._dragger.release()
        Input.show_cursor()

    # -- kare dongusu --------------------------------------------------

    def update(self) -> None:
        if not self._world_ready() or self._character is None:
            return
        if Input.escape_pressed():
            self._action = "back"
            return
        seated = self._seating is not None and self._seating.is_seated
        # Otururken V koltuk kamerasini donguyle degistirir (ic/kaput/takip);
        # yururken FPS <-> 3. sahis gecisi yapar.
        if Input.view_toggle_pressed():
            if seated:
                index = (
                    _SEAT_CAMS.index(self._seat_cam)
                    if self._seat_cam in _SEAT_CAMS
                    else 0
                )
                self._seat_cam = _SEAT_CAMS[(index + 1) % len(_SEAT_CAMS)]
            else:
                self._mode = _THIRD if self._mode == _FPS else _FPS

        delta_x, delta_y = Input.mouse_delta()
        delta_x = max(-60.0, min(60.0, delta_x))
        delta_y = max(-60.0, min(60.0, delta_y))
        holding = self._grabber is not None and self._grabber.held is not None
        dragging = self._dragger is not None and self._dragger.is_dragging
        # Menteseli parca suruklenirken fare bakisi donmez; delta Dragger'a gider.
        manipulating = dragging or (
            holding
            and (Input.secondary_click_down() or Input.middle_click_down())
        )
        if self._mouse_skip > 0:
            self._mouse_skip -= 1
        elif not manipulating:
            if seated:
                # Koltukta bakis araca gorelidir: donen aracla birlikte doner.
                self._look_yaw = clamp(
                    self._look_yaw + delta_x * 0.12, -160.0, 160.0
                )
                self._look_pitch = clamp(
                    self._look_pitch - delta_y * 0.12, -55.0, 55.0
                )
            else:
                self._yaw = (self._yaw + delta_x * 0.12) % 360.0
                self._pitch = max(-60.0, min(60.0, self._pitch - delta_y * 0.12))
        if dragging:
            # Birakma karesinde fare deltasi sicramasin: bir karelik ek kilit.
            self._mouse_skip = max(self._mouse_skip, 1)

        axis_x, axis_z = Input.movement_axis()
        if seated:
            # Otururken yurume girdisi yok; fare bakisi serbest kalir.
            axis_x = 0.0
            axis_z = 0.0
        yaw_rad = math.radians(self._yaw)
        sin_y = math.sin(yaw_rad)
        cos_y = math.cos(yaw_rad)
        move_forward = -axis_z
        move_x = cos_y * axis_x + sin_y * move_forward
        move_z = sin_y * axis_x - cos_y * move_forward

        dt = Window.frame_time()
        running = Input.run_down() and not seated
        jumping = Input.jump_pressed() and not seated
        if Input.ragdoll_pressed() and not seated:
            if self._character.state is CharacterState.RAGDOLL:
                self._character.revive()
            else:
                self._character.trigger_ragdoll()

        ground = self._ground_height(
            self._character.position[0], self._character.position[2]
        )
        self._character.update(
            dt,
            move_x,
            move_z,
            running,
            jumping,
            ground_y=ground,
            colliders=self._colliders,
        )

        # Dis kuvvet: yuruyen karakter kapi/kaputa carparsa iter; birakilan
        # menteşe kendi kendine kapanmaz, sadece bu itmeyle kapanabilir.
        if (
            self._hinge_provider is not None
            and self._character.state is not CharacterState.RAGDOLL
            and not seated
        ):
            speed = math.hypot(move_x, move_z)
            skip = self._dragger.active_hinge if self._dragger is not None else None
            push_hinges(
                self._hinge_provider.hinges,
                self._character.position,
                (move_x, move_z),
                speed,
                dt,
                skip=skip,
            )

        self._update_driving(dt, seated)
        self._update_camera()
        self._update_fuel_aim()
        self._update_grab(dt, (delta_x, delta_y), frozen=dragging)
        self._update_interaction(dt, (delta_x, delta_y))
        if self._update_seating():
            self._update_camera()
        self._chunk_manager.update(self._character.position)
        self._step_net(dt, move_x, move_z, running, jumping)

    def _update_driving(self, dt: float, seated: bool) -> None:
        """Arac surusu: koltukta surucu girdileri, yaya/otoparkta el freni.

        Surucu koltugunda W/S/A/D, SPACE, I, UP/DOWN girdileri `DriveControl`
        uzerinden araca gider. Bosta/yolcudayken arac el freniyle sabit durur
        (motor calisirsa rolantide calismaya devam eder). Surus sonrasi
        karakter koltuga, carpisma kutusu yeni arac pozuna hizalanir.
        """
        vehicle = self._vehicle
        if vehicle is None or self._character is None:
            return
        seat = None
        if seated and self._seating is not None:
            seat = self._seating.current_seat
        driver = seat is not None and seat.seat_id == "driver"
        if driver:
            self._drive_control.update(
                dt,
                vehicle,
                throttle=Input.throttle_down(),
                brake=Input.brake_down(),
                steer=Input.steer_axis(),
                handbrake=Input.handbrake_down(),
                ignition=Input.ignition_pressed(),
                shift_up=Input.shift_up_pressed(),
                shift_down=Input.shift_down_pressed(),
                ground_height=self._ground_height,
                colliders=self._car_collision_world,
            )
        else:
            physics = vehicle.physics
            active = (
                vehicle.engine.running
                or abs(physics.speed) > 1e-3
                or abs(physics.lateral_speed) > 1e-3
            )
            if active:
                vehicle.update_drive(
                    dt,
                    0.0,
                    0.0,
                    0.0,
                    True,
                    self._ground_height,
                    self._car_collision_world,
                )
        self._sync_car_collider()
        if self._seating is not None and self._seating.is_seated:
            self._seating.refresh()
            current = self._seating.current_seat
            if current is not None and self._seating.seat(current.seat_id) is not None:
                self._character.position = [
                    float(current.position[0]),
                    float(current.position[1]),
                    float(current.position[2]),
                ]
                self._character.yaw = self._seating.facing_yaw(current)

    def _sync_car_collider(self) -> None:
        """Statik collider listesindeki araba kutusunu guncel poza tasir."""
        if (
            self._vehicle is None
            or self._colliders is None
            or self._car_box_index < 0
        ):
            return
        minimum, maximum = self._vehicle.chassis_collider()
        self._colliders.update_box(self._car_box_index, minimum, maximum)

    def _step_net(
        self, dt: float, move_x: float, move_z: float, run: bool, jump: bool
    ) -> None:
        """Girdiyi sunucuya iletir, fiziği adimlatir, snapshot'i uygular.

        Faz 1: fizik adimi ve snapshot sunucuda; attach/menteşe/yakit
        istemcide kalir. Tutulan ve attached govdeler `GameClient.apply`
        tarafindan teleport edilmez.
        """
        if self._server is None or self._client is None or self._props is None:
            return
        self._client.send_input(move_x, move_z, run=run, jump=jump, dt=dt)
        self._server.run()
        snapshot = self._client.receive()
        if snapshot is None:
            return
        held = self._grabber.held if self._grabber is not None else None
        self._client.apply(snapshot, self._props, held=held)

    def poll_action(self):
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        Drawing.clear(*Sky.clear_color())
        if not self._world_ready() or self._camera is None:
            return

        self._camera.begin()
        self.draw_world(self._camera, show_character=self._mode == _THIRD)
        self._camera.end()

        width, height = Window.screen_size()
        seated = self._seating is not None and self._seating.is_seated
        seat = self._seating.current_seat if seated else None
        driver = seat is not None and seat.seat_id == "driver"
        mode_text = (
            _SEAT_CAM_LABELS.get(self._seat_cam, self._seat_cam)
            if seated
            else self._mode
        )
        ui.draw_heading(self._world_name.upper(), 24, 18, 22, ui.WHITE)
        ui.text(
            "MOD: {0}   FPS: {1}".format(mode_text, Window.fps()),
            width - 260,
            20,
            15,
            ui.ACCENT,
        )

        if seated:
            self._draw_drive_hud(width, height, driver)
            return

        self._draw_crosshair(width, height)
        self._draw_fuel_panel(height)

        ui.text(
            "WASD hareket   SHIFT kos   SPACE zipla   R ragdoll   V dis bakis   E otur/in",
            24,
            height - 74,
            15,
            ui.MUTED,
        )
        ui.text(
            "SOL TIK (el bos) kapi/kaput/ev kapisi   F esya al/birak/firlat   ESC cikis",
            24,
            height - 54,
            13,
            ui.MUTED,
        )
        ui.text(
            "DEPOYA BAK = YAKIT   EV/DEPO KAPILARI: SOL TIK TUT & CEK",
            24,
            height - 34,
            13,
            ui.MUTED,
        )

    def _draw_drive_hud(self, width: int, height: int, driver: bool) -> None:
        """Koltukta surus gostergeleri: hiz, vites, devir, yakit, motor, mesaj."""
        vehicle = self._vehicle
        if vehicle is None:
            return
        info = self._drive_control.display(vehicle)
        panel_x, panel_w, panel_h = 24, 470, 150
        panel_y = height - panel_h - 46
        Drawing.rectangle(panel_x - 10, panel_y, panel_w, panel_h, 8, 10, 14, 185)
        Drawing.rect_outline(panel_x - 10, panel_y, panel_w, panel_h, 1.0, 255, 255, 255, 45)
        accent = (255, 150, 70) if driver else (120, 170, 235)
        Drawing.rectangle(panel_x - 10, panel_y, 4, panel_h, *accent, 230)

        # Buyuk hiz + vites gostergesi.
        ui.text("{0:3.0f}".format(info["speed_kmh"]), panel_x + 4, panel_y + 8, 56, ui.WHITE)
        ui.text("KM/S", panel_x + 122, panel_y + 44, 14, ui.MUTED)
        gear_color = (80, 235, 120) if info["running"] else ui.DIM
        ui.text(info["gear"], panel_x + 196, panel_y + 8, 56, gear_color)
        ui.text("VITES", panel_x + 196, panel_y + 62, 12, ui.MUTED)

        # Devir cubugu.
        rpm_ratio = clamp(info["rpm"] / 4500.0, 0.0, 1.0)
        bar_x, bar_y, bar_w, bar_h = panel_x + 262, panel_y + 22, 184, 12
        Drawing.rectangle(bar_x, bar_y, bar_w, bar_h, 0, 0, 0, 170)
        Drawing.rect_outline(bar_x, bar_y, bar_w, bar_h, 1.0, 200, 205, 215, 110)
        fill = int((bar_w - 4) * rpm_ratio)
        if fill > 0:
            r = int(230 * rpm_ratio + 40)
            Drawing.rectangle(bar_x + 2, bar_y + 2, fill, bar_h - 4, r, 190, 70, 235)
        ui.text("DEVIR {0}".format(info["rpm"]), bar_x, bar_y + 18, 13, ui.MUTED)

        # Yakit / motor durumu.
        fuel_color = (235, 92, 70) if info["fuel"] < 2.0 else ui.WHITE
        ui.text(
            "YAKIT {0:.1f} L".format(info["fuel"]),
            bar_x,
            panel_y + 54,
            14,
            fuel_color,
        )
        if info["overheated"]:
            motor_text, motor_color = "HARARET! {0:.0f} C".format(info["temp"]), (235, 92, 70)
        elif info["running"]:
            motor_text, motor_color = "MOTOR {0:.0f} C".format(info["temp"]), (80, 235, 120)
        else:
            motor_text, motor_color = "MOTOR KAPALI", ui.MUTED
        ui.text(motor_text, bar_x, panel_y + 74, 14, motor_color)

        # Mesaj ya da atesleme ipucu.
        if info["message"]:
            ui.text(info["message"], panel_x + 4, panel_y + 112, 15, ui.ACCENT)
        elif not info["running"] and driver:
            ui.text("[I] MOTOR CALISTIR", panel_x + 4, panel_y + 112, 15, ui.ACCENT)
        elif not driver:
            ui.text("YOLCU KOLTUGU", panel_x + 4, panel_y + 112, 15, ui.MUTED)
        if not driver:
            hint = "V kamera   E in"
        else:
            hint = (
                "W gaz   S fren/geri   A/D direksiyon   SPACE el freni   "
                "I motor   UP/DOWN vites   V kamera   E in"
            )
        ui.text(hint, 24, height - 30, 13, ui.MUTED)
        ui.text("ESC cikis", width - 110, height - 30, 13, ui.DIM)

    def draw_world(self, camera, show_character: bool = False) -> None:
        """3D dunyayi verilen kamera ile cizer (HUD yok)."""
        if not self._world_ready():
            return
        self._chunk_manager.draw(camera)
        self._start_area.draw(camera)
        if self._vehicle is not None:
            self._vehicle.draw(camera)
        if self._house_doors is not None:
            self._house_doors.draw(camera)
        self._props.draw(camera)

        hinge_point, hinge_active = (None, False)
        if self._dragger is not None:
            hinge_point, hinge_active = self._dragger.arm_target()

        seated = self._seating is not None and self._seating.is_seated
        if seated:
            # Koltukta: karakter/kol cizilmez (arac ici kamera kendi govdesini
            # gormez, kabin icindeki direksiyon/torpido gorunur).
            return
        if show_character and self._character is not None:
            reach_target = None
            reach_amount = 0.0
            if self._grabber is not None and self._grabber.held is not None:
                reach_target = self._grabber.held.position
                reach_amount = 1.0
            elif hinge_active:
                reach_target = hinge_point
                reach_amount = 1.0
            self._character.draw(
                camera, reach_target=reach_target, reach_amount=reach_amount
            )
        elif self._grabber is not None:
            self._grabber.draw(
                camera, reach_target=hinge_point if hinge_active else None
            )

        if (
            self._grabber is not None
            and self._grabber.attach_ready
            and self._grabber.held is not None
        ):
            self._props.draw_preview(self._grabber.held, camera)

    # -- dunya kurulumu ------------------------------------------------

    def _build_world(self, seed: int) -> None:
        self._seed = int(seed)
        self._chunk_manager = ChunkManager(self._surface, seed=self._seed)
        self._chunk_manager.load()
        self._start_area = StartArea(self._surface, seed=self._seed)
        self._start_area.load()
        self._props = PropField(self._surface, spawn_cubes=False)
        self._props.load()
        self._add_garage_floor()
        self._car_parts = CarParts(
            self._surface,
            origin=self._start_area.car_origin,
            yaw_deg=self._start_area.car_yaw,
        )
        self._car_parts.load(self._props)
        # Baslangicta arac tamamen monte ve suruse hazir; parcalar F ile
        # sokulup geri takilabilir, sert carpismada kendiliginden kopar.
        self._car_parts.install_all()
        self._vehicle = Vehicle("garage_car", self._car_parts)
        self._drive_control.reset()
        self._vehicles = [self._vehicle]
        self._fuel = self._vehicle.fuel
        self._seating = Seating(self._car_parts)
        self._aimed_seat = None
        self._fuel_can = self._make_fuel_can()
        self._house_doors = HouseDoors(
            self._surface,
            self._start_area.house_origin,
            self._start_area.house_yaw,
        )
        self._house_doors.load()
        self._hinge_provider = CompositeHingeProvider(
            [self._car_parts, self._house_doors]
        )
        self._dragger = Dragger(
            hinge_provider=self._hinge_provider, reach=_RAY_REACH
        )
        self._fuel.set_can_position(self._fuel_can.body.position)
        self._build_colliders()
        self._place_character(self._start_area.player_spawn)
        self._chunk_manager.update(self._character.position)
        self._loopback = Loopback()
        self._server = GameServer(self._props)
        self._server.attach_transport(self._loopback.server)
        self._client = GameClient(self._loopback.client)
        _LOG.info("netcode loopback hazir (tick_rate=%d)", self._server.tick_rate)
        _LOG.info("DriveScene dunyasi kuruldu (seed=%d)", self._seed)

    def _build_colliders(self) -> None:
        """Ev/garaj/avlu statik kutulari + hareketli araba sasesi (XZ itme)."""
        self._colliders = self._start_area.colliders()
        self._car_box_index = -1
        self._car_collision_world = None
        if self._vehicle is not None:
            minimum, maximum = self._vehicle.chassis_collider()
            self._car_box_index = self._colliders.add_box(minimum, maximum)
            # Arac kendi govde kutusuyla carpismasin diye onu atlayan gorunum.
            self._car_collision_world = self._colliders.without(
                [self._car_box_index]
            )
        _LOG.info("DriveScene colliderlari: %d kutu", self._colliders.count)

    def _dispose_world(self) -> None:
        if self._seating is not None:
            self._seating.exit()
            self._seating = None
        self._aimed_seat = None
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._client is not None:
            self._client.close()
            self._client = None
        if self._loopback is not None:
            self._loopback.close()
            self._loopback = None
        if self._grabber is not None and self._grabber.held is not None:
            self._grabber.update(0.0, GrabInput(), None, allow=False)
        if self._dragger is not None:
            self._dragger.release()
            self._dragger = None
        if self._house_doors is not None:
            self._house_doors.unload()
            self._house_doors = None
        if self._car_parts is not None:
            self._car_parts.unload()
            self._car_parts = None
        if self._props is not None:
            self._props.unload()
            self._props = None
        if self._start_area is not None:
            self._start_area.unload()
            self._start_area = None
        if self._chunk_manager is not None:
            self._chunk_manager.unload()
            self._chunk_manager = None
        self._hinge_provider = None
        self._colliders = None
        self._car_box_index = -1
        self._car_collision_world = None
        self._drive_control.reset()
        self._vehicle = None
        self._vehicles = []
        self._fuel = None
        self._fuel_can = None
        self._aimed_vehicle = None

    def _world_ready(self) -> bool:
        return (
            self._start_area is not None
            and self._chunk_manager is not None
            and self._props is not None
            and self._car_parts is not None
            and self._vehicle is not None
            and self._house_doors is not None
        )

    def _add_garage_floor(self) -> None:
        """Parçalarin uzerinde durabilecegi statik garaj tabani (fizik)."""
        low, high = self._start_area.garage_interior
        top = low[1]
        box = AABB((low[0], top - 0.10, low[2]), (high[0], top, high[2]))
        body = RigidBody(box, is_static=True, friction=0.85, name="garage_floor")
        self._props.add_item(body, [])

    def _make_fuel_can(self):
        """10 L'lik, tutulabilir kirmizi benzin bidonu."""
        factory = PrimitiveFactory(self._surface)
        red = Material(base_color=(176, 54, 40, 255), metallic=0.35, roughness=0.48)
        dark = Material(base_color=(74, 24, 18, 255), metallic=0.20, roughness=0.65)
        metal = Material(base_color=(128, 126, 120, 255), metallic=0.80, roughness=0.32)
        pieces = [
            Piece(mesh=factory.block(0.30, 0.42, 0.18, material=red), material=red),
            Piece(
                mesh=factory.block(0.22, 0.05, 0.05, material=dark),
                material=dark,
                offset=(0.0, 0.245, 0.0),
            ),
            Piece(
                mesh=factory.block(0.045, 0.12, 0.05, material=dark),
                material=dark,
                offset=(-0.10, 0.20, 0.0),
            ),
            Piece(
                mesh=factory.block(0.045, 0.12, 0.05, material=dark),
                material=dark,
                offset=(0.10, 0.20, 0.0),
            ),
            Piece(
                mesh=factory.cylinder(0.035, 0.06, material=metal),
                material=metal,
                offset=(0.085, 0.235, 0.0),
            ),
        ]
        spot = self._start_area.fuel_can_spot
        half = (0.16, 0.24, 0.10)
        spawn = (spot[0], half[1] + 0.02, spot[2])
        body = RigidBody(
            AABB.from_center(spawn, half),
            mass=6.0,
            restitution=0.10,
            friction=0.80,
            name="fuel_can",
        )
        return self._props.add_item(body, pieces)

    def _place_character(self, position) -> None:
        if self._character is None:
            return
        ground = self._ground_height(position[0], position[2])
        self._character.reset(ground)
        self._character.position = [float(position[0]), ground, float(position[2])]

    def _resolve_seed(self, world_name: str) -> int:
        if not world_name:
            return _DEFAULT_SEED
        try:
            for info in WorldStore(self._root).list_worlds():
                if info.name == world_name:
                    return int(info.seed)
        except OSError as exc:
            _LOG.warning("dunya seed okunamadi: %s", exc)
        return _DEFAULT_SEED

    def _ground_height(self, x: float, z: float) -> float:
        height = self._chunk_manager.terrain_height(x, z)
        if self._start_area is not None:
            height = max(height, self._start_area.floor_height(x, z))
        return height

    # -- etkilesim -----------------------------------------------------

    def _update_seating(self) -> bool:
        """E ile koltuga otur/in; bakilan koltugu HUD icin saklar.

        Donus True ise kamera yeniden hesaplanmalidir (oturma durumu degisti).
        """
        if self._seating is None or self._camera is None or self._character is None:
            return False
        # Takilan sokulen koltuklari kare basina yenile (attach F ile olur).
        self._seating.refresh()
        camera = self._camera.raw
        origin = (
            float(camera.position.x),
            float(camera.position.y),
            float(camera.position.z),
        )
        look = (float(camera.target.x), float(camera.target.y), float(camera.target.z))
        forward = normalize(sub(look, origin))

        if self._seating.is_seated:
            seat = self._seating.current_seat
            attached = (
                seat is not None and self._seating.seat(seat.seat_id) is not None
            )
            if seat is None or not attached:
                # Koltuk sokulduyse karakteri guvenli inme noktasina birak.
                self._leave_seat(seat)
                return True
            self._aimed_seat = None
            if Input.seat_pressed():
                self._leave_seat(seat)
                return True
            return False

        can_sit = (
            self._character.state is not CharacterState.RAGDOLL
            and (self._grabber is None or self._grabber.held is None)
            and (self._dragger is None or not self._dragger.is_dragging)
        )
        self._aimed_seat = None
        if not can_sit:
            return False
        seat = self._seating.aimed(origin, forward)
        self._aimed_seat = seat
        if seat is not None and Input.seat_pressed():
            self._enter_seat(seat)
            return True
        return False

    def _enter_seat(self, seat) -> None:
        if self._seating is None or self._character is None:
            return
        if self._dragger is not None:
            self._dragger.release()
        if not self._seating.enter(seat):
            return
        self._character.sit(seat.position, facing_yaw=self._seating.facing_yaw(seat))
        self._aimed_seat = None
        self._look_yaw = 0.0
        self._look_pitch = 0.0
        self._seat_cam = _CAM_COCKPIT
        self._drive_control.reset()

    def _leave_seat(self, seat) -> None:
        if self._seating is None or self._character is None:
            return
        if seat is None:
            seat = self._seating.current_seat
        if seat is None:
            return
        ground = self._ground_height(seat.exit[0], seat.exit[2])
        point = self._seating.exit_position(seat, ground_y=ground)
        x, z = point[0], point[2]
        if self._colliders is not None:
            x, z = self._colliders.resolve_circle(x, z, 0.30, ground)
        ground = self._ground_height(x, z)
        seat.exit = (x, ground, z)
        self._character.stand(seat.exit)
        self._seating.exit()
        self._aimed_seat = None
        # Inince kamera aracin bakis yonunu ve pitch'ini devralir.
        if self._vehicle is not None:
            self._yaw = (self._vehicle.physics.yaw_deg + self._look_yaw) % 360.0
            self._pitch = clamp(self._look_pitch, -60.0, 60.0)

    @staticmethod
    def _seat_label(seat) -> str:
        return "SURUCU KOLTUGU" if seat.seat_id == "driver" else "YOLCU KOLTUGU"

    def _update_grab(self, dt: float, mouse_delta, frozen: bool = False) -> None:
        camera = self._camera.raw
        origin = (
            float(camera.position.x),
            float(camera.position.y),
            float(camera.position.z),
        )
        look = (float(camera.target.x), float(camera.target.y), float(camera.target.z))
        forward = normalize(sub(look, origin))
        up = (0.0, 1.0, 0.0)
        right = normalize(cross(forward, up))

        if self._mode == _FPS:
            arm_origin = add(add(origin, mul(right, 0.24)), (0.0, -0.32, 0.0))
        elif self._character is not None:
            px, py, pz = self._character.position
            arm_origin = (px, py + 1.42, pz)
        else:
            arm_origin = origin

        if frozen:
            # Menteseli parca suruklenirken manipulasyon girdileri notr kalir;
            # TAB/RMB/MMB/tekerlek/F suruklemeyi bozmaz.
            data = GrabInput(
                mouse_delta=mouse_delta,
                ray_origin=origin,
                forward=forward,
                right=right,
                up=up,
                arm_origin=arm_origin,
            )
        else:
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
        seated = self._seating is not None and self._seating.is_seated
        allow = (
            self._character.state is not CharacterState.RAGDOLL
            and not seated
        )
        self._grabber.update(dt, data, self._props, allow, can_grab=True)
        self._can_pick = (
            not frozen
            and not seated
            and self._grabber.held is None
            and self._grabber.can_pick(self._props, origin, forward)
        )

    def _update_interaction(self, dt: float, mouse_delta) -> None:
        if self._fuel is not None and self._fuel_can is not None:
            self._fuel.set_can_position(self._fuel_can.body.position)

        holding = self._grabber is not None and self._grabber.held is not None
        seated = self._seating is not None and self._seating.is_seated
        allow = (
            self._character is not None
            and self._character.state is not CharacterState.RAGDOLL
        )
        if holding or not allow or seated:
            # El doluyken, ragdoll'da ya da koltukta mentese/kapak etkilesimi
            # yok: Dragger birakilir, yakit/kapak toggle'i hic calismaz.
            if self._dragger is not None:
                self._dragger.release()
            self._can_pick = False
            # Koltukta arac menteseleri update_drive icinde ilerler; burada
            # yalnizca ev kapilari ilerletilir (cift adim olmasin).
            self._update_hinge_springs(dt, skip_car=seated)
            return

        camera = self._camera.raw
        origin = (
            float(camera.position.x),
            float(camera.position.y),
            float(camera.position.z),
        )
        look = (float(camera.target.x), float(camera.target.y), float(camera.target.z))
        forward = normalize(sub(look, origin))
        right = normalize(cross(forward, (0.0, 1.0, 0.0)))

        hit = self._hinge_hit(origin, forward)
        lmb_down = Input.primary_click_down()
        lmb_pressed = Input.primary_click_pressed()
        self._dragger.update(
            dt,
            origin,
            forward,
            mouse_delta,
            lmb_down=lmb_down,
            lmb_pressed=lmb_pressed,
            ray_hit=hit,
            camera_right=right,
        )
        if self._dragger is not None and self._dragger.is_dragging:
            # Surukleme sirasinda yakit/kapak toggle'i calismaz; yaylar ilerler.
            self._can_pick = False
            self._update_hinge_springs(dt)
            return
        if self._vehicle is not None:
            self._vehicle.update(dt, hit, lmb_down, lmb_pressed)
        elif self._car_parts is not None:
            self._car_parts.update_hinges(dt)
        if self._house_doors is not None:
            self._house_doors.update(dt)

    def _update_hinge_springs(self, dt: float, skip_car: bool = False) -> None:
        """Yakit guncellemeden mentese yaylarini ilerletir."""
        if not skip_car and self._car_parts is not None:
            self._car_parts.update_hinges(dt)
        if self._house_doors is not None:
            self._house_doors.update(dt)

    def _update_fuel_aim(self) -> None:
        """Kamera depo kapagina bakiyorsa o araci HUD icin secer (v4 kurali)."""
        if self._camera is None or not self._vehicles:
            self._aimed_vehicle = None
            return
        camera = self._camera.raw
        position = (
            float(camera.position.x),
            float(camera.position.y),
            float(camera.position.z),
        )
        look = (float(camera.target.x), float(camera.target.y), float(camera.target.z))
        forward = normalize(sub(look, position))
        self._aimed_vehicle = Vehicle.aimed(self._vehicles, position, forward)

    def _hinge_hit(self, origin, forward):
        """Kamera ray'ini 0.15 m adimlarla tarar; en yakin mentese isabeti."""
        provider = self._hinge_provider
        if provider is None:
            return None
        steps = int(_RAY_REACH / _RAY_STEP)
        for index in range(1, steps + 1):
            distance = index * _RAY_STEP
            point = add(origin, mul(forward, distance))
            for part_id, hinge in provider.hinges.items():
                if part_id != CAP_PART_ID and self._car_parts is not None:
                    item = self._car_parts.item(part_id)
                    if item is not None and not item.attached:
                        continue
                if hinge.contains_point(point):
                    return {
                        "hit": True,
                        "point": point,
                        "distance": distance,
                        "name": part_id,
                    }
        return None

    # -- kamera --------------------------------------------------------

    def _update_camera(self) -> None:
        px, py, pz = self._character.position
        ragdoll = self._character.state is CharacterState.RAGDOLL
        yaw_rad = math.radians(self._yaw)
        pitch_rad = math.radians(self._pitch)
        dir_x = math.sin(yaw_rad) * math.cos(pitch_rad)
        dir_y = math.sin(pitch_rad)
        dir_z = -math.cos(yaw_rad) * math.cos(pitch_rad)

        seat = None
        if self._seating is not None and self._seating.is_seated:
            seat = self._seating.current_seat
        car_parts = self._car_parts
        if seat is not None and car_parts is not None:
            # Koltuk kamerasi araca sabitlenir: arac egilince/donunce kamera
            # onunla birlikte hareket eder; fare bakisi araca gore doner.
            origin = car_parts.origin
            rotation = car_parts.rotation
            world_yaw = math.radians(car_parts.yaw_deg + self._look_yaw)
            world_pitch = math.radians(self._look_pitch)
            look_x = math.sin(world_yaw) * math.cos(world_pitch)
            look_y = math.sin(world_pitch)
            look_z = -math.cos(world_yaw) * math.cos(world_pitch)
            driver = seat.seat_id == "driver"
            if self._seat_cam == _CAM_CHASE:
                target = add(origin, (0.0, 1.05, 0.0))
                distance = 5.8
                position = (
                    target[0] - look_x * distance,
                    target[1] - look_y * distance + 1.25,
                    target[2] - look_z * distance,
                )
                self._camera.move_to(position, target)
            else:
                if self._seat_cam == _CAM_HOOD:
                    local_eye = _HOOD_EYE
                elif driver:
                    local_eye = _COCKPIT_EYE
                else:
                    local_eye = _PASSENGER_EYE
                eye = add(origin, quat_rotate(rotation, local_eye))
                target = (
                    eye[0] + look_x * 10.0,
                    eye[1] + look_y * 10.0,
                    eye[2] + look_z * 10.0,
                )
                self._camera.move_to(eye, target)
        elif self._mode == _FPS:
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
        seated_view = seat is not None and self._seat_cam != _CAM_CHASE
        base_fov = 68.0 if seated_view else 50.0
        target_fov = 28.0 if zooming else base_fov
        self._fov += (target_fov - self._fov) * 0.25
        self._camera.set_fov(self._fov)

    # -- HUD -----------------------------------------------------------

    def _draw_crosshair(self, width: int, height: int) -> None:
        holding = self._grabber is not None and self._grabber.held is not None
        attach = self._grabber is not None and self._grabber.attach_ready
        dragging = self._dragger is not None and self._dragger.is_dragging
        seated = self._seating is not None and self._seating.is_seated
        seat_aim = None if (holding or seated) else self._aimed_seat
        # El doluyken ya da koltukta mentese ipucu gosterilmez.
        hinge = (
            not holding
            and not seated
            and self._dragger is not None
            and self._dragger.target_info() is not None
        )
        active = (
            (self._can_pick and not holding)
            or hinge
            or attach
            or seat_aim is not None
            or seated
        )
        if attach or dragging or seat_aim is not None or seated:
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

        label = None
        color = ui.ACCENT
        if seated:
            label = "[E] IN"
            color = (80, 235, 120)
        elif seat_aim is not None:
            label = "[E] OTUR"
            color = (80, 235, 120)
        elif dragging:
            label = "TUT & CEK"
            color = (80, 235, 120)
        elif hinge:
            label = "[SOL TIK] TUT & CEK"
            color = (80, 235, 120)
        elif attach:
            label = "[F] TAK"
            color = (80, 235, 120)
        elif active:
            label = "[F] AL"
            color = ui.ACCENT
        if label is not None:
            label_width = ui.measure(label, 14)
            ui.text(label, center_x - label_width // 2, center_y + 16, 14, color)
        if seated:
            seat = self._seating.current_seat
            name = self._seat_label(seat) if seat is not None else "KOLTUK"
            name_width = ui.measure(name, 12)
            ui.text(name, center_x - name_width // 2, center_y + 36, 12, color)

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

    def _draw_fuel_panel(self, height: int) -> None:
        """Yalnizca depo kapagina bakilan aracin yakit barini cizer (v4)."""
        vehicle = self._aimed_vehicle
        if vehicle is None:
            return
        fuel = vehicle.fuel
        state = fuel.display_state()
        litre = float(state["litre"])
        capacity = float(state["kapasite"])
        ratio = 0.0 if capacity <= 0.0 else max(0.0, min(1.0, litre / capacity))

        bar_x = 24
        bar_y = height - 148
        bar_width, bar_height = 250, 14
        Drawing.rectangle(bar_x - 10, bar_y - 30, 292, 66, 8, 10, 14, 150)
        Drawing.rectangle(bar_x, bar_y, bar_width, bar_height, 0, 0, 0, 160)
        Drawing.rect_outline(bar_x, bar_y, bar_width, bar_height, 1.0, 220, 150, 70, 180)
        fill = int((bar_width - 4) * ratio)
        if fill > 0:
            Drawing.rectangle(bar_x + 2, bar_y + 2, fill, bar_height - 4, 235, 152, 62, 235)
        try:
            index = self._vehicles.index(vehicle) + 1
        except ValueError:
            index = 1
        ui.text(
            "ARABA-{0} DEPO {1:.1f} / {2:.0f} L".format(index, litre, capacity),
            bar_x,
            bar_y - 22,
            15,
            ui.WHITE,
        )
        if self._fuel_can is not None:
            ui.text(
                "BIDON {0:.1f} L".format(float(state["bidon_litre"])),
                bar_x + 8,
                bar_y + 20,
                13,
                ui.MUTED,
            )
        if state["kapak_acik"]:
            cap_text = "KAPAK: ACIK"
            cap_color = (80, 235, 120)
        else:
            cap_text = "KAPAK: KAPALI"
            cap_color = ui.MUTED
        ui.text(cap_text, bar_x + 120, bar_y + 20, 13, cap_color)
        if fuel.filling:
            ui.text("AKTARIM...", bar_x + 232, bar_y + 20, 13, (80, 235, 120))
