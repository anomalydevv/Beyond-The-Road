# AI GELISTIRICI KILAVUZU — Beyond The Road

Bu dosya, projede calisan bir yapay zekanin hizli ve dogru is yapmasi icin yazildi.
Kod yazmadan once bu dosyayi oku; mimari kurallarina uy.

---

## 1. Proje ozeti

- **Ne:** The Long Drive tarzı, sonsuz yol/dunya hedefli 3D araba oyunu (gelistirme asamasinda).
- **Dil:** Python 3.10+ (okul makinelerinde de calisir).
- **Grafik:** raylib -> `pyray`.
- **Fizik:** `AnomalyEngine/physics` (saf Python, raylib'siz).
- **Guncelleme:** GitHub commit SHA tabanli otomatik guncelleme (opsiyonel).

## 2. Calistirma

```bat
run.bat                 :: Python + raylib otomatik kurulum, oyunu baslatir
run.bat --skip-update   :: guncellemeyi atla (gelistirirken)
run.bat --selftest      :: gizli pencerede shader/model dogrulama (oyun acmaz)
python main.py --skip-update
```

Gerekli paketler: `raylib>=5.0`, `opencv-python>=4.8`, `numpy>=1.24` (bkz. `requirements.txt`).

## 3. DEGISMEZ KURALLAR

1. **GameCore asla raylib/pyray cagirmaz.** Her raylib islemi `AnomalyEngine/wrappers/`
   altindaki bir sarmalayicidan gecer. Gereken sarmalayici yoksa **once onu yaz**, sonra kullan.
2. **Istisna:** sadece motor katmani (`AnomalyEngine/wrappers/`, `rig.py`, `effects/`,
   `materials/`) raylib'i dogrudan cagirabilir.
3. **God class / god file yok.** Her sinif tek sorumluluk; her dosya tek konu.
4. **Yeni raylib API'si kullanmadan once sarmalayici ekle** ve `wrappers/__init__.py`'ye export et.
5. Oyun mekanikleri `GameCore/` icinde; motor altyapisi `AnomalyEngine/` icinde yasar.
6. Her anlamli aracta `LogManager` kullan (INFO/DEGUB). Sessiz `print` yok (launcher haric).

## 4. Dizin haritasi

```
main.py                      Launcher: log -> update -> bootstrap/menu
run.bat                      Python/raylib otomatik kurulum + baslat
settings.json                Kullanici ayarlari (auto_update=false varsayilan)
version.json                 Yerel commit SHA (updater yazar)

AnomalyEngine/               MOTOR KATMANI
  __init__.py                __version__
  config.py                  UpdateConfig (repo, whitelist, protected paths)
  settings.py                Settings.load/save
  logging_manager.py         LogManager (tekil, logs/<tarih>.log)
  bootstrap.py               Pencere + MainMenu dongusu + --selftest
  rig.py                     ProceduralRigModel (CPU skinning, prosedurel animasyon)
  materials/material.py      Material (baseColor, metallic, roughness, normal map)
  effects/surface.py         SurfaceShader (tek gecisli aydinlatma + sis)
  effects/beam.py            BeamShader (lazer/isin)
  shaders/*.vs|fs            GLSL kaynaklari
  physics/                   FIZIK (yeni)
    math3d.py                tuple vektor yardimcilari
    shapes.py                Sphere, AABB, Plane + bounds/translate
    collision.py             Contact uretimi + raycast
    body.py                  RigidBody (entegrasyon)
    joints.py                DistanceJoint, HingeJoint, SpringJoint
    world.py                 PhysicsWorld (step/cozumleme)
  update/                    GitHub guncelleme paketleri
  wrappers/                  raylib sarmalayicilari (bkz. bolum 6)
  net/                       Faz 1 server/client iskeleti (saf Python)
    messages.py              InputCommand, BodyState, Snapshot + dict donusumu
    loopback.py              Loopback/Endpoint (threadsiz iki yonlu kuyruk)
    server.py                GameServer: komut kuyrugu + props.step + snapshot
    client.py                GameClient: girdi gonderir, snapshot uygular
    selftest.py              `python -m AnomalyEngine.net.selftest`

GameCore/                    OYUN KATMANI
  menu.py                    MainMenu: ekranlar, video arka plan, gecis, oyun baslatma
  scene_manager.py           SceneManager: kayit/switch/update/draw
  character.py               Character durum makinesi (IDLE/WALK/RUN/JUMP/RAGDOLL)
  props.py                   Fizikli kupler + araba parcalari (tek world, attach)
  car_parts.py               Tampon/kaput/koltuk/direksiyon/kolon/kapi/cam parcalari
  vehicle.py                 Vehicle: car_parts + kendi FuelSystem + depo hedefleme
  colliders.py               StaticColliders: XZ daire-kutu itmesi (ev/garaj/sase)
  grabber.py                 TLDR tutma: F al/birak/firlat, RMB 4 yon, MMB dondur
  ui.py                      Paylasilan UI cizim/olcum yardimcilari (font uzerinden)
  world_store.py             Binary dunya kaydi (saves/*.btrw)
  screens/
    main_screen.py           Ana menu (TEK OYNA / BIRLIKTE / AYARLAR / CIKIS)
    worlds_screen.py         Dunya listesi + olustur + OYNA
    settings_screen.py       Ayarlar (GUNCELLEME toggle)
    together_screen.py       Birlikte oyna ekrani
    transition.py            Olusturma gecis animasyonu
    drive_scene.py           Surus sahnesi (col dunyasi + baslangic alani)
    test_scene.py            Eski test sahnesi (artyk menude kayitli degil)

  interact/
    hinge.py                 HingedPart (aci, yay, isabet kutusu)
    dragger.py               Sol tik surukleme; hinge_provider destekli
    provider.py              CompositeHingeProvider (CarParts + HouseDoors)
    fuel.py                  FuelSystem (40 L depo, 10 L bidon, kapak, aktarim)
    selftest.py              `python -m GameCore.interact.selftest`

  structures/
    start_area.py            TLD baslangic alani (ev+garaj+avlu+parca noktalari)
    house.py                 CSG ev prefabi (oda+depo ic duzen) + collision_boxes
    garage.py                CSG garaj prefabi + collision_boxes + interior_bounds
    house_doors.py           Ev/depo menteseli kanatlar (Dragger'a hazir)
    cactus.py                CSG kaktus 5x3 + >60 m LOD cache
    power_pole.py            CSG elektrik diregi ornekleri
    yard.py                  Avlu prop'lari (cit, su deposu, varil, tabela)

assets/                      models, textures, fonts, BTR.png, menu_bg.mp4
saves/  logs/  .backup/      Calisma zamani verileri (guncellemede korunur)
```

## 5. Baslangic akisi

```
main.py
  LogManager.session_start
  Settings.load
  auto_update acik mi? -> Updater.run (raylib'den ONCE)
  bootstrap.run()
     Window.open
     MainMenu(root, video, settings).load()
     dongu: menu.update() | Drawing.begin(); menu.draw(); Drawing.end()
     menu.unload(); Window.close()
  LogManager.session_end
```

Oyun baslama: `worlds_screen` -> `MainMenu._start_game` -> `SceneManager.switch("drive")`
-> `DriveScene.on_enter(world_name)` -> her karede `DriveScene.update()/draw()`.
`DriveScene` dunya seed'ini `WorldStore` kaydindan okur; TestScene dosyasi
geriye donuk referans olarak durur ama menude kayitli degildir.

## 6. Sarmalayici katalogu (`AnomalyEngine/wrappers`)

| Sinif | Ne yapar | Onemli API |
|---|---|---|
| `Window` | pencere/dongu | `open`, `close`, `is_open`, `set_target_fps`, `frame_time`, `time`, `fps`, `screen_size` |
| `Drawing` | 2D + cizgi | `begin`, `end`, `clear`, `text`, `rectangle`, `line`, `rect_outline`, `line_3d`, `lines_3d` (toplu batch), `text_font`, `measure_font`, `begin/end_blend_additive` |
| `Input` | tus/fare | `key_down/pressed`, `mouse_position`, `movement_axis`, `run_down`, `jump_pressed`, `ragdoll_pressed`, `grab_pressed/down/released`, `equip_pressed(TAB)`, `zoom_down(Z)`, `secondary_click_down(RMB)`, `middle_click_down(MMB)`, `scroll`, `view_toggle_pressed`, `escape_pressed`, `mouse_delta`, `hide/show_cursor` |
| `Camera3D` | 3D kamera | `begin/end`, `set_position`, `set_target`, `move_to`, `.raw` |
| `Shader` | GLSL | `load`, `set_float/vec2/vec3/vec4`, `begin/end`, `unload`, `.raw` |
| `ModelLoader` | model yukle | `.load(path, material) -> ModelInstance` |
| `ModelInstance` | model ciz | `.draw(position, scale, camera, axis, angle)`, `.unload` |
| `AnimatedModel` | iskelet animasyon | `.load`, `play(name, loop, speed)`, `update`, `draw`, `unload` |
| `PrimitiveFactory` | kure/silindir/blok | `.sphere`, `.cylinder`, `.block` -> `Shape` |
| `Shape` | primitif ciz | `.draw(position, scale, camera, axis, angle)`, `.unload` |
| `Raycaster` | 3D ray | `from_ray`, `from_screen`, `cast_sphere/box/triangle/mesh`, `nearest` |
| `RenderTexture` | off-screen 3D | `.load`, `begin/end`, `draw(rect)`, `unload` |
| `VideoPlayer` | MP4 arka plan | `.load`, `update`, `draw_cover`, `unload` |
| `Font` | TTF | `.load`, `.raw`, `.unload` |
| `CsgModel` | CSG mesh -> Model | `.build(mesh, palette, albedo=None)`, `.draw(pos, scale, camera, orientation, pivot, tint)`, `.unload` |
| `Texture` | Texture2D (nearest) | `Texture(path).load()`, `.raw`, `.unload` |

Kural: burada bir metot yoksa once buraya ekle, `wrappers/__init__.py`'de disa ac.

## 7. Fizik modulu (`AnomalyEngine/physics`)

Saf Python; GameCore dogrudan kullanabilir (raylib cagirmaz).

### Sekiller (`shapes.py`)
- `Sphere(center, radius)`
- `AABB(minimum, maximum)` / `AABB.from_center(center, half_extents)`
- `Plane(normal, offset)` / `Plane.through(point, normal)` (normal birimlenir)
- `shape_center`, `shape_bounds`, `translate(shape, delta)`

### Carpisma (`collision.py`)
- `collide(a, b) -> Contact | None` — normal **a'dan b'ye**; penetrasyon pozitif.
  Destek: sphere-sphere, sphere-AABB, AABB-AABB, sphere-plane, AABB-plane.
- `ray_sphere(origin, direction, sphere) -> RayHit | None`
- `ray_aabb(origin, direction, box) -> RayHit | None`

### Cisim (`body.py`)
```python
RigidBody(shape, mass=1.0, is_static=False, restitution=0.15,
          friction=0.6, linear_damping=0.05, gravity_scale=1.0)
```
- `position`, `bounds()`, `velocity`, `apply_force`, `apply_impulse`, `teleport`, `integrate(dt, gravity)`
- Donme yoktur (nokta kutlesi + sekil).

### Eklemler (`joints.py`)
- `DistanceJoint(a, b, anchor_a, anchor_b, rest_length, stiffness, damping)`
- `HingeJoint(a, b, anchor_a, anchor_b, axis)` — iki capayi ayni noktada tutar; eksen etrafinda donus serbest. `angle()` donme takibi olmadigi icin 0.
- `SpringJoint(a, b, ..., stiffness=0.5, damping=0.2)` — yumusak yay.

### Dunya (`world.py`)
```python
world = PhysicsWorld(gravity=(0, -9.81, 0), iterations=6)
ground = world.add_body(RigidBody(Plane.through((0, 0, 0), (0, 1, 0)), is_static=True))
ball = world.add_body(RigidBody(Sphere((0, 3, 0), 0.5), mass=2.0, restitution=0.4))
world.step(dt)          # entegre + carpisma + eklem
```
- `add_body/remove_body`, `add_joint/remove_joint`
- `slop`, `correction` ayarlanabilir; `step` dt'yi 0..0.05 araligina kirpar.

### Rotasyon / pivot destegi
- `math3d` kuaterniyon: `quat_identity`, `quat_mul`, `quat_normalize`,
  `quat_from_axis_angle`, `quat_from_euler`, `quat_rotate`, `quat_to_axis_angle`.
- `RigidBody`: `orientation` (Quat), `angular_velocity`, `active`; `integrate` donusu
  uygular; `set_orientation`, `rotate_by`, `apply_angular_impulse`.
- `Shape.draw_rotated(position, scale, camera, orientation, pivot, tint)` ve
  `Shape.draw_wires_rotated(...)`: kuaterniyon + yerel **pivot** etrafinda cizer
  (raylib `draw_model_ex` / `draw_model_wires_ex`). Kapi gibi parcalar pivotla doner.
- Not: `collide` hala eksen hizali AABB kullanir; orientation gorsel/dinamiktir,
  carpisma sekli donmez (yaklasik).

### Sinirlar (bilerek)
- Sadece hareketli cisim + statik zemin; donme/atalet tensorsu, yumusak govde, CCD yok.
- AABB-AABB en kucuk eksen boyunca ayirir (tek temas noktasi). Karmasik yiginlar icin
  birden fazla iterasyon (`iterations`) gerekir.
- Mentese, gercek eksen kilitli 3-DOF kisit degil; nokta kisitidir. Yeterli oldugunda kullan,
  tam menteşe fizigi gerekiyorsa `joints.py`'ye acisal kisit ekle.

## 8. Karakter + prosedurel rig (`AnomalyEngine/rig.py`)

- `ProceduralRigModel.load()`: GLB bind-pose vertexlerini okur (numpy), omuz/kalca pivotlarini
  bbox'tan cikarir, bolgesel agirliklarla CPU skinning yapar.
- `pose(arm_left, arm_right, arm_lower, leg_left, leg_right, tilt=0)`:
  - `arm_left/arm_right`: omuz ileri-geri salinimi (X ekseni, derece).
  - `arm_lower`: **kolun yana acilma acisi (Z ekseni, derece)**. Buyuk negatif deger kolu
    asagi/iceri indirir; **mutlak degeri kucultmek kollari disari acar**.
    Ornek: `-110` (iceri) -> `-100` (daha disari) -> `-90` (tam asagi).
  - `leg_left/right`: bacak salinimi; `tilt`: govde devrilmesi (ragdoll).
    `tilt` artik **zemin (min_y) pivotundan** doner; govde yere yatar, havada asili kalmaz.
  - `reach_side`, `reach_target` (model-yerel), `reach_amount`: tutulan objeye dogru
    kol vertexlerini esnetir (jelly stretch). `Character.draw(reach_target=world,...)`
    dunya hedefini yerel uzaya cevirip `pose`'a verir.
- `Character` (`GameCore/character.py`) bu degerleri duruma gore uretir:
  IDLE `-100`, WALK `-98`, RUN `-93`, JUMP `70` (kollar yukari), RAGDOLL rastgele.
  Ragdoll'da FPS kamera yuksekligi de dusurulur (`DriveScene._update_camera`).
  `Character.update(..., ground_y=0.0)` ve `reset(ground_y=0.0)` zemin seviyesini
  disaridan alir; eski cagrilar varsayilan 0 ile aynen calisir.

## 9. Sahne ve menu

- `SceneManager`: `register(name, scene)`, `switch(name, **kwargs)`, `update`, `draw`,
  `poll_action`, `exit_current`, `unload_all`. Sahne sozlesmesi: `load`, `update`, `draw`,
  `unload`, istege bagli `on_enter(**kwargs)`, `on_exit`, `poll_action() -> action`.
- `MainMenu`: `_screens` (main/settings/worlds/together) + `SceneManager` icinde `drive`.
  Aksiyon sozlestirmesi: `"quit"`, `"back"`, ekran adi, `("create", ad)`, `("play", ad)`.
- `DriveScene`: FPS/3. sahis, WASD + SHIFT + SPACE + R + V + ESC; sol tik
  mentese/kapak, F esya, RMB/MMB/TAB/Tekerlek/Z Grabber semasi. Kamera
  `_update_camera` (TestScene mantigi). Her karede sira: karakter -> kamera ->
  yakit hedefi -> Grabber -> ray/Dragger/Vehicle -> chunk -> `PropField.step`.
  `Vehicle.update` yakit + mentese yaylarini tek kez ilerletir;
  `HouseDoors.update` ev kapilarini. Arac her karede sabit kare hizinda
  guncellenmez, yalnizca etkilesim/mentese durumu guncellenir (surus yok).
- `StartArea`: ev/garaj/avlu yerlesimi; `part_spots` (11 parca), `car_origin`,
  `car_yaw`, `player_spawn`, `fuel_can_spot`, `garage_interior`, `floor_height`,
  `colliders()` (StatikColliders: ev/garaj duvarlari + avlu govdeleri).
  Garaj tabani icin sahne statik AABB ekler; parcalar `CarParts.teleport_item`
  ile yerlestirilir. `PropField(spawn_cubes=False)` eski kubleri kapatir.
- `TestScene` (eski): yalnizca referans; menude kayitli degil.

### 9.1 Test sahnesi mekanikleri (The Long Drive tarzi tutma)

- `GameCore/props.py` → `PropField`: tek `PhysicsWorld`; kupler + araba parcalari
  (`Item`: body + `Piece` listesi + opsiyonel `attach`). `load`, `step`, `draw`,
  `pick`, `add_item`, `orientation/set_orientation`, `preview_target`, `attach`,
  `draw_preview`, `bodies`, `unload`. Kuplerde MMB ile `body.orientation` (kuaterniyon)
  uygulanir; ustteki beyaz isaret donusu gorunur kilar. `PropField(spawn_cubes=False)`
  baslangic kuplerini kapatir; `pick` statik destek govdelerini atlar.
- `GameCore/car_parts.py` → `CarParts`: ~70 parcali gorsel sase (undertray, rocker, fender,
  valance, hood bay, cowl, roof, A/B/C pil, quarter panel, trunk, grille, far/stop, ayna,
  egzoz, jant/disk, teker arch) + 11 sokulebilir parca (tampon, kaput, koltuk, direksiyon,
  kolon, sol/sag kapi, sol/sag cam, on/arka cam). Tek `_D` boyut tablosu; parca kokeni =
  attach, pivot (0,0,0) → takinca bosluksuz/flush oturur. Her parca ayri `RigidBody`.
  Sahne entegrasyonu: `item(part_id)` ve `teleport_item(part_id, pos, orientation=None)`.
  Gorsel referans: `screenshots/car_*.png` (off-screen raylib render).
- Takma: parca elde iken `attach` noktasina bakinca (mesafe <= 4.5 m, aci
  ~10° / dot >= 0.985, isin sapmasi `max(0.35, distance*tan(10°))`, soket
  normali kameraya donuk) `Grabber.attach_ready` olur; `PropField.draw_preview`
  modeli hedefte yari yesil + **yesil tel kafes (outline)** ve attach donusuyle
  hizali hedef kutusu cizer. Onizleme, takili cizimle ayni `attach`
  position/orientation/pivot transformunu kullanir. F (tap) ile `attach` edilir
  (govde pasiflesir). F basili tutulursa firlatma cubugu kazanir, takma olmaz.
  Test: `python -m GameCore.attach_preview_selftest`.
- `GameCore/grabber.py` → `Grabber` + `GrabInput` (TLDR semasi):
  - **F** tek bas: bakilan objeyi alir; tutarken **F** tek bas: birakir.
  - **F basili tut**: `charge` (~1.1s) dolar; birakinca `6 + 24*charge` hiziyla firlatir.
    HUD'da "FIRLATMA GUCU" cubugu.
  - **RMB basili + fare**: objeyi 4 yonde kaydirir (`_offset_x/_offset_y`, kamera sag/up).
  - **MMB basili + fare**: objeyi dondurur (`set_rotation`).
  - **Tekerlek**: `hold_distance` (0.7..carry_max).
  - **TAB**: objeyi one, dik, varsayilan konuma getirir.
  - **Z** veya bos elde **RMB**: zoom (fov 50 <-> 28, yumusak).
  - Mesafe: alirken `reach=3.2`, tasirken `carry_max=3.8`.
- 3. sahista ayri silindir kol cizilmez; **gercek karakter rig'i** `Character.draw(
  reach_target=...)` ile tutulan objeye dogru esner (CPU skinning, jelly stretch).
  FPS'te ise `Grabber.draw` iki parcali esnek silindir + el kuresi cizer.
- Akis: `TestScene.update`: RMB/MMB basiliyken kamera donmez (fare objeyi kontrol eder)
  -> karakter -> kamera (+zoom) -> `Grabber.update` -> `PropField.step(dt)`.
- HUD: crosshair, `[F] AL` ipucu, firlatma gucu cubugu. Ragdoll'da tutma kapali.

### 9.2 Dalga C API'leri (arac, ev kapilari, collider, doku)

- `GameCore/vehicle.py` -> `Vehicle(vehicle_id, car_parts, level=2.5)`:
  `id`, `car_parts`, `fuel` (FuelSystem), `tank_position()`,
  `chassis_collider() -> (min, max)`, `update(dt, ray_hit, lmb_down,
  lmb_pressed)` (fuel + `car_parts.update_hinges`), `draw(camera)`,
  `aim_score(pos, forward)`, static `aimed(vehicles, pos, forward,
  max_dist=4.0, min_dot=0.985)`. HUD yalnizca `aimed` sonucu icin cizilir;
  yakit bari artik sabit degil.
- `GameCore/structures/house_doors.py` -> `HouseDoors(surface, house_origin,
  house_yaw)`: `load`, `update(dt)`, `draw(camera)`, `unload`, `hinges`
  (`front_door`, `storage_door`), `hinge_from_hit(hit)`. Kanatlar
  `assets/textures/door_wood.png` albedo'suyla cizilir; CSG evin kapi
  bosluklariyla ayni olculeri kullanir.
- `GameCore/interact/provider.py` -> `CompositeHingeProvider(providers)`:
  `.hinges` birlesik sozluk; `hinge_from_hit` once kaynagin metodunu, yoksa
  nokta taramasini kullanir. Sahne `Dragger(hinge_provider=provider, reach=3.4)`
  ile hem araba hem ev kapilarini surukler. `Dragger.arm_target()` ->
  `(nokta, aktif)`; sahne bunu FPS `Grabber.draw(reach_target=...)` veya
  3. sahis `Character.draw(reach_target=...)` icin kullanir (tutulan esya
  onceliklidir).
- `GameCore/colliders.py` -> `StaticColliders`: `add_box(min, max)`,
  `add_yawed_box(center, size, yaw)`, `resolve_circle(x, z, radius)`,
  `boxes`, `count`, `clear`. `Character.update(..., colliders=colliders)`
  XZ itmesini uygular; zemin yuksekligi yine `ground_y` ile gelir.
- `StartArea.colliders()` ev/garaj `collision_boxes()` + avlu govdelerini
  birlestirir; sahne araba `chassis_collider()`'ini de ekler. Ev/garaj
  tabanlari collider almaz (fizik duzlemi + `floor_height`).
- Doku baglama: `CsgModel.build(mesh, palette, albedo={grup: yol})`.
  Albedo verilen grup beyaz tint + `Material(albedo_path=...)` ile cizilir;
  digerleri palet renginde kalir. Yollar proje kokune goreli
  (`assets/textures/*.png`), 32 px/m box UV, nearest filtre.
  Ev gruplari: wall/trim/wall_inner=wood_wall, foundation=stone_base,
  roof=roof_tile, floor/furniture=floor_wood, door=door_wood, glass duz.
  Garaj: wall/roof/trim/metal=metal_panel, floor=stone_base, wood=wood_wall,
  rubber/barrel duz.
- `CsgModel.build` ayni renk + doku anahtarina sahip gruplari tek Model'de
  birlestirir (draw call ve doku yukleme tasarrufu); grup etiketi `a+b` olur.
- FPS: `ChunkManager.draw` kameraya gore arkada/>220 m chunk'lari atlar ve
  uzaklik sirali cizer; `CactusField` >60 m'de tek govdeli LOD cache'i
  kullanir; `PowerLines`/`wire_visible` >120 m telleri cizmez;
  `Drawing.lines_3d(segments, r, g, b)` telleri/otu tek batch'te cizer.
- `SurfaceShader.update/update_material` ayni kamera konumu ve materyal
  degerlerini tekrar GPU'ya yazmaz. `LogManager` varsayilan INFO seviyesinde
  debug kaydi uretmez (`BTR_LOG_LEVEL=DEBUG` ile acilir).

## 10. Varliklar (assets)

- `assets/models/character.glb` — Quaternius CC0 (lisans `LICENSE_Quaternius.txt`).
- `assets/textures/` — 32x32 pixel-art: `wood_wall`, `stone_base`, `roof_tile`,
  `floor_wood`, `door_wood`, `metal_panel` (albedo, nearest filtre).
- `assets/fonts/ChakraPetch-SemiBold.ttf` — UI fontu (`Font` 64px taban).
- `assets/BTR.png` — logo; `assets/menu_bg.mp4` — menu video arka plani.
- FBX desteklenmez; Blender'dan **glTF 2.0 (.glb)** veya **.obj** olarak disa aktar.
- Desteklenen model formatlari: `.obj .gltf .glb .iqm .m3d .vox`.

## 11. Guncelleme sistemi

- `UpdateConfig` (repo/branch/timeout/limits) tek yerden.
- `Updater.run()`: yerel `version.json` commit'i vs GitHub `main` SHA'si.
- Fark varsa zipball indir -> `PackageInstaller` guvenli acar (zip traversal reddi) ->
  sadece `updatable_roots` altindakiler degisir -> `version.json` yazilir -> `restart_required`.
- Korumali yollar: `saves/ logs/ version.json config.local.json .git .backup`.
- Her guncellemede `.backup/<zaman>/` (son 2). Hata olsa bile oyun eski surumle acilir.
- `GITHUB_TOKEN` sadece ortam degiskeninden; asla commit edilmez.

## 12. Gozlem / hata ayiklama

- Log: `logs/<YYYY-MM-DD>.log`. Ayrintili cagri izi: `set BTR_LOG_LEVEL=DEBUG`.
- `run.bat --selftest`: gizli pencerede shader + materyal + kure/blok + model dogrular.
- LogManager tekil: `LogManager.get()`.

## 13. Yeni ozellik eklerken kontrol listesi

**Yeni raylib cagrisi gerekiyorsa**
1. `AnomalyEngine/wrappers/` icine sarmalayici metot/sinif ekle (LogManager ile).
2. `wrappers/__init__.py`'de disa ac.
3. Oyun kodunda sarmalayiciyi kullan; asla `pyray` import etme.

**Yeni fizik kullanimi**
1. `AnomalyEngine.physics`'ten sekil + `RigidBody` al.
2. `PhysicsWorld`'e ekle; her karede `world.step(Window.frame_time())`.
3. Cizim icin govde konumunu kullan (`body.position`). Fizik cizim yapmaz.

**Yeni sahne**
1. `GameCore/screens/` icine `load/update/draw/unload/on_enter/on_exit/poll_action` ile sinif yaz.
2. `MainMenu` veya uygun yerde `SceneManager.register` + `switch`.
3. Sahnede raylib yok; `wrappers` + `GameCore.ui` kullan.

**Yeni eklem/carpisma tipi**
1. `collision.py`'ye fonksiyon ekle ve `collide` dispatch'ine bagla (normal a->b).
2. `joints.py`'de `Joint.solve` sozlesmesine uy.
3. `__init__.py`'de disa ac; `AI_GUIDE.md` bolumunu guncelle.

**Yeni dunya verisi**
- `GameCore/world_store.py` binary formatini surumle (`_VERSION`). JSON'a gecme.

## 14. Anti-pattern listesi

- GameCore icinde `import pyray` / `from pyray import ...` — YASAK.
- UI metnini `Drawing.text` ile ham cizmek yerine `GameCore.ui.text` kullan (font).
- Ayni dosyaya birden fazla sorumluluk yigmak (God file).
- Gereksiz soyutlama, kullanilmayan sinif/ikon/dosya.
- `saves/`, `logs/`, `version.json` gibi korumali yollari updater beyaz listesine eklemek.
- Doviz/donme fizigi varmis gibi davranmak (RigidBody'de angular velocity yok).

## 15. Bilinen sinirlar / sonraki adimlar

- Araba fiziği ve sonsuz dunya henuz yok (planlanan: `GameCore/physics`, `GameCore/world`).
- Fizik: statik zemin + rigid body + kupeler + araba parcalari + mentese var;
  tekerlek/suspansiyon ve tam OBB carpismasi yok. Orientation/angular destekli;
  carpisma sekli eksen hizali AABB kalir (donmus kutu gorsel doner).
- Sunucu/istemci dunya modeli (Minecraft benzeri) faz 1 iskeleti olarak var:
  `AnomalyEngine/net/` loopback + `GameServer`/`GameClient` (bkz. bolum 16).
  Gercek ayrik istemci ve authoritative gameplay faz 2'de; `saves/` binary.
- Menu disi oyun dongusu `DriveScene`: col dunyasi + baslangic evi/garaji + araba
  govdesi + TLDR tutma + mentese/yakit + ev/depo kapilari. TestScene dosyasi
  yalnizca referans.
- Ev/garaj duvarlari, buyuk avlu govdeleri ve araba sasesi icin statik XZ
  collider var; parca donusu gorsel, carpisma eksen hizali AABB kalir.
  Mobilya kutulari da collider listesine dahildir (ic mekanda itme).
- Araba surusu/tekerlek/suspansiyon henuz yok; arac konumu sabit, yalnizca
  yakit/mentese/parca etkilesimi guncellenir.
- Baslangic alani zemin yuksekligi 0 kabul edilir; `ChunkManager.terrain_height`
  ile `StartArea.floor_height` (garaj 0.30 / ev 0.35) birlestirilir.
- Ana menude 3D karakter on izlemesi artik yok (kaldirildi); `character_preview.py` silindi.

---

Bu kilavuz mimari degistikce guncellenmelidir. Yeni modul/API eklediginde ilgili bolumu guncelle.

## 10.1 Menteşe davranışı (TLD)

- HingedPart.update: hedef yokken (bırakılmış) yay yok; sürtünme hızı söndürür,
  açı korunur. elease() kapatmaz. snap() anında ayarlar.
- Dış kuvvet: pply_external(delta_deg) / pply_external_impulse(deg_s).
  GameCore.interact.push.push_hinges(hinges, pos, move_dir, speed, dt, skip)
  karakter çarpmasını torka çevirir; DriveScene her karede çağırır.
- StaticColliders.resolve_circle(x, z, radius, y, height): y verilirse dikey
  aralıkla kesişmeyen kutular (kapı üstü lento, pencere üstü) yok sayılır.
  Character zemini geçirir; y=None eski davranış.
- Ev ön kapısı HouseDoors içinde 62° aralık başlar.

## 16. Netcode (faz 1)

Amac: singleplayer'da bile ayni surecte loopback ile baglanan server/client
mimarisi. Fizik adimi ve durum snapshot'i sunucuda; oyuncu girdisi istemciden
komut olarak gider; render istemci durumundan okur. Gecikme 0'dir.

- Paketler (`AnomalyEngine/net/`, saf Python; raylib importu YOK):
  - `messages`: `InputCommand(frame, move_x, move_z, run, jump, dt)`,
    `BodyState(name, position, velocity, orientation, active)`,
    `Snapshot(frame, bodies, attached)` (dataclass). `to_dict` / `from_dict`
    ve modul duzeyinde `serialize` / `deserialize` (test icin dict).
  - `loopback`: `Loopback` iki uc uretir (`server`, `client`); `Endpoint`
    `send` / `poll` / `drain` / `close` / `pending`. Thread yok; iki yonlu
    kuyruk ayni surecte.
  - `server`: `GameServer(props, tick_rate=60)`; `submit(command)`,
    `step()` (birikmis komutlari sirayla isler, her komut icin
    `props.step(command.dt)`), `snapshot()` (tum dinamik govdeler +
    `attached` haritasi), `attach_transport(endpoint)`, `close()`,
    `run()` (loopback'ten komut cek -> step -> snapshot -> uca yaz).
    Ayni komut dizisi ayni sonucu verir. Tick/snapshot sayaci DEBUG loglanir.
  - `client`: `GameClient(transport)`; `send_input(move_x, move_z, run,
    jump, dt, frame=None)`, `receive()` (en son snapshot), `apply(snapshot,
    props, held=None)`. `apply` teleport + velocity + orientation uygular;
    tutulan (`grabber.held` ya da `held` parametresi), statik ve
    `snapshot.attached` govdeleri teleport ETMEZ. `attached` haritasi
    yalnizca okunur/raporlanir; attach mantigi istemcide kalir.
- Tick akisi (`DriveScene.update` sonu): karakter/kamera/etkilesim/chunk
  guncellenir -> `client.send_input(...)` -> `server.run()` (fizik adimi) ->
  `client.receive()` -> `client.apply(...)`. Eski `props.step(dt)` cagrisi
  kaldirildi; davranis ayni kalir.
- Mentese, yakit, attach ve grab faz 1'de istemcide kalir; fizik step'i
  sunucudadir. Server ve client ayni surecte ayni `PropField`'i paylasir.
- Faz 2: menteşe/yakit authoritative; snapshot interpolasyonu; gercek
  TCP/UDP tasima; istemci tahmini + girdi onaylama; ayrik dunya kopyasi.

## 17. Surus, cam saydamligi, dagilma ve arac ici kamera (Dalga E)

- **Saydam camlar:** `glass` primitifleri ayri GLB'lerde (`*_glass.glb`,
  `tools/split_glass.py`). `Piece.transparent=True`; `PropField.draw` opaklari
  cizdikten sonra `Drawing.begin_blend_alpha()` ile camlari cizer. Cam materyali:
  `Material(base_color=(118,178,214,46), metallic=0.60, roughness=0.06)`.
- **Arac ici:** `CarParts._build_interior` torpido, iki kadran (ibreler
  `set_dashboard(speed_mps, rpm)`), orta konsol/vites/el freni, dikiz aynasi,
  ikiz guneslik, tavan tutamaklari, torpido gozu, pedallar. `set_steering(steer)`
  direksiyon jantini dondurur. `set_pose(position, yaw_deg, pitch_deg=0,
  roll_deg=0)` gorsel yatis/dalma; `rotation` property.
- **Arac fiziği (`GameCore/car_physics.py`):** yumusak direksiyon, yana kayma
  (`lateral_speed`, el freniyle drift), roll/pitch (viraj/gaz/fren/zemin),
  `velocity_vector()`, `consume_impact()`.
- **Surus kontrolu (`GameCore/drive_control.py`):** `DriveControl.update(dt,
  vehicle, throttle, brake, steer, handbrake, ignition, shift_up, shift_down,
  ground_height, colliders)`. Koltukta surucu: W gaz, S fren (dururken basili
  tut = R, R'de geri gaz), A/D direksiyon, SPACE el freni, I atesleme, UP/DOWN
  manuel vites, V kamera dongusu (COCKPIT/HOOD/CHASE), E in.
- **Dagilma:** `CarParts.detach_on_crash(impact_mps, forward, right)` esik
  tablosu `_PartSpec.fragility` (km/h); `detach_part`, `install_all`,
  `attached_ids`; `PropField.detach(body)`. Baslangicta `DriveScene` tum
  parcalari `install_all()` ile takar. `Vehicle.update_drive` her karede
  parca durumunu yeniler ve carpismada dagilmayi tetikler.
- **Koltuk kamerasi:** `DriveScene._update_camera` koltukta aracin
  `origin`/`rotation` degerlerinden `_COCKPIT_EYE`/`_PASSENGER_EYE`/`_HOOD_EYE`
  kullanir; fare bakisi `_look_yaw/_look_pitch` araca gorelidir.
- **Test:** `python -m GameCore.drive_selftest` (3/3) + tum eski selftestler.
