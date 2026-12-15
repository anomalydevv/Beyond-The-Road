# Beyond The Road — Kalıcı Notlar

Python + pyray/raylib. The Long Drive tarzı araba fiziği ve sonsuz dünya.
Her bilgisayarda (okul makineleri dahil) çalışacak; otomatik GitHub güncellemesi.

## KESİN KURAL — Raylib doğrudan kullanılmaz

- **GameCore ve tüm oyun kodu pyray/raylib fonksiyonlarını doğrudan çağıramaz.**
- Her raylib işlemi `AnomalyEngine/wrappers/` altındaki bir sarmalayıcıdan geçer.
- Gereken sarmalayıcı yoksa **önce yeni sarmalayıcı yazılır**, sonra oyun kodu onu kullanır.
- İstisna: yalnızca **AnomalyEngine motor katmanı** (`AnomalyEngine/wrappers/`, `rig.py`, `effects/`)
  doğrudan raylib çağırabilir. GameCore asla.
- `GameCore/ui.py` artık doğrudan raylib çağırmaz; çizimleri `Drawing` sarmalayıcısı üzerinden yapar.
- Mevcut doğrudan çağrılar teknik borçtur; o dosyaya dokunulduğunda sarmalayıcıya taşınır.
- Hazır sarmalayıcılar: `Window` (frame_time/time/fps/size), `Input` (hareket/aksiyon/mouse/cursor),
  `Drawing` (2D + line_3d), `Camera3D`, `Shader`, `AnimatedModel`, `ModelLoader`, `PrimitiveFactory`,
  `Raycaster`, `VideoPlayer`, `Font`, `RenderTexture`.

## Kesin mimari kuralları

- **God class / god file YOK.** Her sınıfın tek sorumluluğu; her dosya tek konu.
- Motor katmanı: `AnomalyEngine/` (config, updater, bootstrap, ileride rendering/physics/input).
- Oyun mekanikleri: `GameCore/` (araba fiziği, dünya üretimi, gameplay — şimdilik boş paket).
- Oyun kodu bu sürümde yazılmadı; sadece güncelleme sistemi + iskelet.

## Güncelleme sistemi (onaylı kararlar)

- Yöntem: **commit SHA tabanlı**. `api.github.com/repos/anomalydevv/Beyond-The-Road/commits/main`
  ile uzak SHA okunur, `version.json` ile karşılaştırılır.
- Fark varsa o SHA'nın zipball'ı indirilir, güvenli biçimde açılır, sadece beyaz listedeki
  yollar değiştirilir; `version.json` güncellenir; süreç yeni kodla yeniden başlar (`os.execv`).
- Tamamen otomatik, onay sorusu yok. Dev için `--skip-update` bayrağı var.
- Güncelleme sonrası yeniden başlatma `subprocess.call([python, main.py, "--skip-update"])` ile
  yapılır (Windows'ta boşluklu yol `os.execv` ile bozuluyordu — düzeltildi).
- Ağ/zip hatasında **eski sürümle açılır** (asla bloklamaz). Log: `logs/updater.log`.
- Korunan yollar: `saves/`, `logs/`, `version.json`, `config.local.json`, `.git`.
- Değiştirilebilir kökler: `AnomalyEngine/`, `GameCore/`, `assets/`, `main.py`, `run.bat`,
  `requirements.txt`, `README.md`.
- Yedek: her güncellemede `.backup/<zaman>/`; son 2 yedek tutulur.
- Güvenlik: sabit repo/branch, zip traversal reddi, boyut sınırı, opsiyonel `GITHUB_TOKEN`.

## Günlük sistemi + raylib sarmalayıcı

- `AnomalyEngine/logging_manager.py` — `LogManager` (tek sorumluluk): oturum açılış/kapanışını
  sessizce `logs/<YYYY-MM-DD>.log` dosyasına yazar. Varsayılan seviye INFO; tam çağrı izi için
  `BTR_LOG_LEVEL=DEBUG`.
- `AnomalyEngine/wrappers/` — pyray sarmalayıcıları: `Window`, `Drawing`, `Input`, `Shader`, `Raycaster`. Her metot
  `LogManager`'a bilgi verir (açılış/kapanış INFO, çağrılar DEBUG). `_raylib.py` import
  gürültüsünü bastırır ve eksik raylib için anlamlı hata verir.
- `AnomalyEngine/shaders/beam.vs|fs` + `AnomalyEngine/effects/beam.py` — ışın/lazer shader'ı:
  `BeamShader.load()`, `draw(origin, target, width, glow, color, intensity, time)` (additive blend,
  ekran-uzayı ışın). Uniform'lar: `u_resolution`, `u_origin`, `u_target`, `u_width`, `u_glow`,
  `u_time`, `u_intensity`, `u_color`.
- `bootstrap.py` artık doğrudan pyray yerine sarmalayıcıları kullanır.
- `main.py` oturumu `session_start`/`session_end` ile sarar; kritik hata loglanır.

## Sarmalanacaklar (henüz sarmansız) — KURAL: yeni raylib API'si kullanmadan önce sarmalayıcı ekle

- `Camera3D` + `begin_mode_3d/end_mode_3d` (şu an `bootstrap.selftest` ham pyray kullanıyor).
- `Texture` / `RenderTexture` tam sarmalayıcısı (materyal yükleme şimdilik `load_texture` kullanıyor).
- Ses: `init_audio_device`, `Sound`, `Music`.
- 2D/3D şekiller, image/texture, `RenderTexture`.
- Zamanlama/animasyon: `get_frame_time`, `get_fps`.
- Asset yükleme: `load_model`, `load_texture`, `load_font`.
- Raycast dışı çarpışmalar: box-box, sphere-sphere.
- Not: `PrimitiveFactory`/`Shape` şu an `Any` tipiyle `SurfaceShader` alır (döngüsel import olmasın diye).

## Yüzey shader + küre/blok üretici

- `AnomalyEngine/effects/surface.py` — `SurfaceShader`: tek geçişli, ucuz gerçekçi aydınlatma
  (güneş + hemispheric ambient + spec + rim + sis). `load()`, `apply_to(model)`, `update(camera)`,
  `set_light`, `set_fog`, `unload`. Shader dosyaları: `shaders/surface.vs|fs`.
- `AnomalyEngine/wrappers/meshes.py` — `PrimitiveFactory.sphere(...)` / `.block(...)`: mesh üretir,
  modeli kurar, yüzey shader'ını **otomatik** uygular; `Shape.draw(position, scale, camera)`.
- `main.py --selftest` (veya `run.bat --selftest`): gizli pencerede shader + küre + blok doğrular,
  etkileşimsiz çıkar. Güncellemeyi atlar.

## Materyal + model yükleme (Blender)

- `AnomalyEngine/materials/material.py` — `Material(base_color, metallic, roughness, normal_strength,
  albedo_path, normal_path)`. Unity benzeri metal/rough + normal map. `load`, `bind_to`, `apply_uniforms`, `unload`.
- `SurfaceShader.apply_material_to(model, material)` + her çizimde `update_material(material)`.
- `AnomalyEngine/wrappers/model.py` — `ModelLoader(surface).load(path, material=None)` →
  `ModelInstance.draw(position, scale, camera, axis, angle)` / `unload()`. Desteklenen: `.obj`,
  `.gltf`, `.glb`, `.iqm`, `.m3d`, `.vox`.
- **FBX:** raylib FBX yüklemez. Blender'dan `File > Export > glTF 2.0 (.glb)` veya `Wavefront (.obj)`
  seç; yükleyici bunları doğrudan kullanır. (`.fbx` verilirse açıklayıcı hata fırlatılır.)
- Normal map, vertex tangent gerektirmez: shader'da türev tabanlı TBN (`dFdx/dFdy`) kullanılır.
- `PrimitiveFactory.sphere/block` artık `material=` alır (yoksa `color`'dan `Material` üretir).
- Metal görünüm ucuz sahte çevre yansımasıyla desteklenir (pahalı IBL/SSR yok).

## Oyun dünyası mimarisi (planlanan, henüz kodlanmadı)

- Dünya **server** tarafında çalışacak; Minecraft benzeri **server/client** modeli.
- Yönetici izni gerektirmeyecek: kullanıcı seviyesinde yerel süreç + loopback/TCP.
- Dünya kayıtları **binary** olacak (`saves/` altında, JSON değil). Versiyonlu chunk/başlık yazımı.
- Şu an sadece ana menü var; oyun döngüsü/mekanik henüz yok.

## Ana menü + ayarlar

- `settings.json` → `auto_update: false` iken GitHub güncellemesi **çalışmaz** (varsayılan false).
  Diğer alanlar: `window_width`, `window_height`, `fullscreen`, `video_background`.
- `AnomalyEngine/settings.py` — `Settings.load(root)` / `Settings.save(root)`.
- `GameCore/menu.py` — `MainMenu`: ekran denetleyicisi (main / settings / worlds / together),
  video arka plan, yüksek çözünürlüklü font, karakter ön izlemesi, geçiş animasyonu.
- Ana menü butonları: **TEK OYNA, BIRLIKTE OYNA, AYARLAR, CIKIS**. Sol alta "Made in iskender (AnomalyDev)".
- Ayarlar: solda kategori, sağda seçenek. Şu an yalnızca **GUNCELLEME** kategorisi var;
  **otomatik güncelleme** toggle'ı `settings.json`'a yazar. (Video kapatma seçeneği kaldırıldı.)
- Dünyalar: `GameCore/world_store.py` ile `saves/*.btrw` **binary** kayıt (magic+version+seed+zaman+isim).
  `GameCore/screens/worlds_screen.py`: dünya listesi + isim girişi + OLUSTUR.
- Oluştur akışı: `GameCore/screens/transition.py` → dönen tekerlek, buton tam ekrana büyür,
  dönen alev ışınları, siyah "YUKLENIYOR" ekranı.
- `AnomalyEngine/wrappers/video.py` — `VideoPlayer`: OpenCV ile MP4 çözer, RGBA'yı raylib dokusuna yazar.

## Font ve karakter ön izlemesi

- Font: **Chakra Petch SemiBold** (`assets/fonts/ChakraPetch-SemiBold.ttf`, SIL OFL).
  `AnomalyEngine/wrappers/font.py` 64px tabanla yükler + bilinear filtre → küçük yazılar da net.
  Tüm UI metni `GameCore/ui.text/measure` üzerinden çizilir.
- Karakter: **Quaternius CC0** animasyonlu karakter (`assets/models/character.glb`, ~1.7MB,
  "Ultimate Animated Characters"; 17 klip). Lisans `assets/models/LICENSE_Quaternius.txt`.
- Ön izleme: `GameCore/character_preview.py` + `AnomalyEngine/wrappers/render_texture.py` —
  ana menüde sağ tarafta Idle animasyonu ile dönen karakter + yumuşak gölge.
- Yeni raylib aracı: `RenderTexture` sarmalayıcısı (off-screen 3D).

## Rig animasyon sistemi

- `AnomalyEngine/wrappers/animation.py` — `AnimatedModel` + `AnimationClip`:
  `load`, `play(name, loop, speed)`, `update(dt)`, `draw(position, scale, camera, axis, angle)`, `unload`.
  17 klip yükler (Idle, Walk, Run, Jump, Death, Roll, ...). Kare ilerletme `update_model_animation` ile.
  Animasyonlu mesh boyu `mesh.animVertices` üzerinden ölçülür (raylib bind bbox'ı yanıltıcı).
- `GameCore/character.py` — `Character` durum makinesi: IDLE / WALK / RUN / JUMP / RAGDOLL.
  WASD yönüne döner, yerçekimi + zıplama, hıza göre Idle/Walk/Run, havada Jump.
  `trigger_ragdoll()` → Death klibi + gövde devrilmesi (basitleştirilmiş ragdoll), `revive()`.
- `GameCore/screens/lab_screen.py` — 3D "Test Alani": zemin + grid + takip kamerası.
  Kontroller: **WASD** hareket, **SHIFT** koş, **SPACE** zıpla, **R** ragdoll/revive, **ESC** çıkış.
- Akış: dünya oluştur → geçiş animasyonu → laboratuvar (dünya adıyla).
- Ana menü ön izlemesi artık `Idle` animasyonunu oynatır.

## Test sahnesi + sahne yöneticisi

- `GameCore/scene_manager.py` — `SceneManager`: sahneleri kaydeder, tembel yükler, switch/update/draw,
  `exit_current` ile temiz çıkar.
- `GameCore/screens/test_scene.py` — **Test Sahnesi**: FPS kontrolcü (varsayılan), **V ile GTA benzeri
  dış bakış**. Mouse look, WASD, SHIFT koş, SPACE zıpla, R ragdoll, ESC çıkış. HUD'da mod + FPS sayacı.
- Dünyalar ekranında **OYNA** butonu: seçili dünyayı Test Sahnesi'nde başlatır. OLUŞTUR → geçiş → oyun.
- FPS modunda karakter gizlenir (kafa içi görüntü olmasın diye), 3. şahısta görünür.

## Dosya haritası

- `main.py` — launcher: update → bootstrap (oyun).
- `run.bat` — py3/py/python/python3/py3 otomatik algılama, raylib otomatik kurulum.
- `AnomalyEngine/config.py` — `UpdateConfig` (tek yerden yapılandırma).
- `AnomalyEngine/update/` — `github_client`, `version_store`, `installer`, `updater`, `models`.
- `AnomalyEngine/bootstrap.py` — geçici doğrulama penceresi (oyun mantığı değil).
- `GameCore/` — oyun mekanikleri için rezerve boş paket.

## Görev kaydı

- [x] Mimari + güncelleme planı (onaylandı).
- [x] Scaffold: config, update paketi, main, bootstrap, GameCore, requirements, .gitignore.
- [x] `run.bat` (otomatik Python algılama + kütüphane kurulumu).
- [x] LogManager + raylib sarmalayıcıları (`Window`, `Drawing`, `Input`), günlük oturum aç/kapa.
- [x] `Shader` sarmalayıcısı + ışın/lazer efekti (`effects/beam.py`, `shaders/beam.*`).
- [x] `Raycaster` sarmalayıcısı (`wrappers/raycast.py`): gerçek 3D raycast (küre/kutu/üçgen/mesh),
      ekrandan ışın + en yakın isabet (`RayHit`).
- [x] Ucuz gerçekçi yüzey shader'ı + `PrimitiveFactory` (küre/blok, shader otomatik).
- [x] `--selftest` (gizli pencere) ve `run.bat --selftest` ile uçtan uca doğrulama.
- [x] Ana pencere: yazılar kaldırıldı, yüzey shader'lı dönen küp (`bootstrap.run`).
- [x] Materyal sistemi (metal/rough + normal map) ve `ModelLoader` (OBJ/glTF/GLB, Blender dostu).
- [x] `settings.json` (auto_update=false), auto-update kapatma, debug küp kaldırıldı.
- [x] Ana menü: video arka plan + BTR logosu + sade BASLA/CIKIS; video sarmalayıcısı.
- [x] 4 butonlu menü, ayarlar (kategoriler; sadece Güncelleme toggle), dünyalar + binary kayıt,
      oluşturma geçişi (tekerlek/alev/siyah loading).
- [x] Yüksek çözünürlüklü Chakra Petch fontu; tüm metinler font üzerinden.
- [x] Quaternius CC0 animasyonlu karakter (GLB) + ana menüde render texture ön izlemesi.
- [x] Rig animasyon sistemi (AnimatedModel) + Character (walk/run/jump/ragdoll) + 3D Test Alani.
- [x] Kural: raylib doğrudan yasak; yeni sarmalayıcılar (Camera3D, Input aksiyon, Window time/fps).
- [x] SceneManager + TestScene (FPS kontrolcü, V dış bakış, FPS sayacı) + dünyalar ekranında OYNA.
- [x] Modele otomatik oturan prosedürel rig + CPU skinning (kollar düzeltildi), kamera/sis/FPS düzeltmeleri.
- [x] `git init -b main` + remote + ilk commit `8f3e803` + push (origin/main).
- [ ] İleride: araba fiziği (GameCore/physics), sonsuz dünya (GameCore/world), rendering.

## Notlar

- Güncelleme oyun açılmadan, raylib import edilmeden önce çalışır → bozuk güncelleme oyunu kilitlemez.
- Okul bilgisayarı: pip `--user` + `--break-system-packages` fallback kullanılır.
- Gizli bilgi/anahtar commit edilmez; `GITHUB_TOKEN` yalnızca env'den okunur.

## Sonraki adım

Oyun iskeleti: `AnomalyEngine/bootstrap.py` penceresini gerçek motor döngüsüne çevir,
GameCore'a araç fiziği ve sonsuz dünya modüllerini ayrı sınıflar olarak ekle.

## Guncel rig (prosedurel) - onemli

- Character artik modelin kendi animasyonlarini kullanmaz; AnomalyEngine/rig.py icindeki ProceduralRigModel model bbox'indan omuz/kalca pivotlarini otomatik cikarir, vertex'leri agirliklandirip CPU skinning yapar (numpy).
- Kollar T-pose'dan gercek omuz hizasindan asagi indirilir; yurume/kosma salinimi, ziplama ve ragdoll prosedureldir.
- Test sahnesi: fare yatayi dogru yone doner, FPS goz yuksekligi 1.62, sis koyu (zemin parlakligi giderildi).
- Kural istisnasi: AnomalyEngine motor katmani (wrappers/, rig.py, effects/) raylib cagirabilir; GameCore cagiramaz.
- Gereksinim: numpy (requirements.txt).

## Son isler (2026-12-11)

- [x] Karakter kollari biraz daha disa acildi: `GameCore/character.py` arm_lower
  IDLE/RESET -110 -> -100, WALK -108 -> -98, RUN -103 -> -93. (Buyuk negatif = iceri;
  mutlak deger kuculdukce kollar disari acilir.)
- [x] `AnomalyEngine/physics/` paketi eklendi (saf Python, raylib'siz):
  `math3d.py` (vektor), `shapes.py` (Sphere/AABB/Plane), `collision.py`
  (sphere-sphere, sphere-AABB, AABB-AABB, sphere/AABB-plane + raycast),
  `body.py` (RigidBody), `joints.py` (Distance/Hinge/Spring), `world.py`
  (PhysicsWorld step + impuls cozumleme + eklem dongusu). `__init__.py` export.
- [x] `AI_GUIDE.md` eklendi: tum motor mimarisi, sarmalayici katalogu, fizik API,
  rig/arm_lower semantigi, sahne/update sistemi, yeni ozellik ekleme kontrol listesi.
- Not: Fizik dogrulandi (top duzlemde y~0.498'de duruyor, raycast 4.0). Donme/angular yok.

## Son isler 2 (2026-12-11)

- [x] Ragdoll havada asili kalma duzeltildi: `AnomalyEngine/rig.py` tilt pivotu kalcadan
  zemine (`min_y`) alindi; govde yere yatiyor. `TestScene._update_camera` ragdoll'da
  FPS goz yuksekligi 1.62 -> 0.32, 3. sahis hedef/distance dusuruldu.
- [x] Ana menudeki 3D karakter on izlemesi kaldirildi: `GameCore/menu.py` temizlendi,
  `GameCore/character_preview.py` silindi.
- [x] `GameCore/props.py`: `PropField` — statik Plane zemin + 6 yer cekimli AABB kup
  (`PhysicsWorld`), step/draw/pick/unload.
- [x] `GameCore/grabber.py`: `Grabber` — sol tik basili tutunca jelibon gibi uzayan kol
  (2 parcali silindir + el kuresi, sinus salinim), obje gravity_scale=0 + yay hiziyla
  tasiniyor, birakinca yer cekimi acilip obje mevcut hizla firlar.
- [x] `AnomalyEngine/wrappers/input.py`: `primary_click_pressed/down` eklendi.
- [x] `TestScene` entegrasyonu: props step/draw, grab update/draw, HUD sol tik ipucu.
- Not: Kup yere y~0.348'de oturuyor (beklenen 0.35). Character onizleme dosyasi kaldirildi.
- [ ] Isik/golge ve kup donmesi (angular) yok; kupeler eksen hizali.

## Son isler 3 (2026-12-11) - F/G/Z tutma

- [x] `Grabber` yeniden yazildi (The Long Drive tarzi):
  - Mesafe siniri: `reach=3.2` (alma), `carry_max=4.0` (tasma).
  - F: nisan alinan (ekran merkezi) objeyi dogrudan ele alir; tutarken F mod dongusu
    HAND -> FREE -> MOUSE -> HAND; kaynasmisken F ayirir. Yeni alma sadece FPS
    (`can_grab`); 3. sahista tutulan obje/model esnemesi izlenir.
  - G: birakir. Z: tutulan obje baska kup ile yuzey temasindaysa kaynastirir (offset kilit).
  - Obje tutulurken gravity_scale=0 + yay hizi; birakinca mevcut hizla firlar.
- [x] `AnomalyEngine/rig.py` `pose(...)` reach parametreleri: kol vertexleri hedefe dogru
  gercekten esner. `GameCore/character.py` `draw(reach_target=...)` dunya->yerel cevirim.
- [x] 3. sahista ayri silindir kol cizilmez; karakter modeli esner. FPS'te Grabber kolu cizilir.
- [x] `Input`: `grab_pressed`(F), `drop_pressed`(G), `weld_pressed`(Z) eklendi.
- [x] `TestScene`: F/G/Z akisi, HUD mod gostergesi (TUT: HAND/FREE/MOUSE).
- [x] `PropField.bodies()` eklendi; `_touching` yakinlik kontrolu (Z kaynastirma).
- Not: Grabber mantigi test edildi (grab/weld/F ayir/G birak geciyor). Mod dongusu ve
  rig stretch pencere acilmadan dogrulanamadi (raylib cizim).
- [ ] Kupeler eksen hizali; kaynasma donme icermiyor.

## Son isler 4 (2026-12-11) - TLDR birebir kontrol (3'u gecersiz kilar)

- Web arastirmasi (fandom/Steam/Reddit) ile TLDR kontrolleri dogrulandi:
  F al/birak, F basili = firlatma cubugu, RMB = objeyi 4 yon, MMB = dondur,
  tekerlek = uzak/yakin, TAB = dik konum, Z/RMB = zoom.
- `GameCore/grabber.py` tamamen yeniden yazildi: `GrabInput` dataclass + TLDR semasi.
  Mod dongusu ve Z-kaynastirma kaldirildi. Charge (1.1s) + firlatma (6+24*charge).
- `GameCore/props.py`: `set_rotation/rotation` + quaternion->axis-angle gorsel donus.
- `AnomalyEngine/wrappers/input.py`: grab_down/released, secondary/middle click,
  scroll, equip(TAB), zoom(Z) eklendi; drop/weld/primary_click kaldirildi.
- `AnomalyEngine/wrappers/camera.py`: `set_fov` (zoom).
- `TestScene`: RMB/MMB basiliyken kamera donmez; crosshair, [F] AL ipucu,
  firlatma gucu cubugu, zoom fov gecisi; 3. sahista rig esnemesi korunuyor.
- Dogrulama: tap F=birak, 0.5s tut=charge 0.47 -> firlatma hizi ~18.4, RMB offset,
  MMB rotasyon, scroll mesafe testleri gecti. Pencere gorseli dogrulanmadi.

## Son isler 5 (2026-12-11) - pivot/rotasyon + araba parcalari

- [x] Motor rotasyon/pivot: `math3d` kuaterniyonlari (identity/mul/normalize/
  from_axis_angle/from_euler/rotate/to_axis_angle), `RigidBody` orientation +
  angular_velocity + active + integrate donus, `world` pasif govde atlama.
- [x] `Shape.draw_rotated` + `draw_wires_rotated`: kuaterniyon + yerel pivot,
  draw_model_ex / draw_model_wires_ex.
- [x] `GameCore/props.py` yeniden: `Item`/`Piece` (mesh+offset+orientation+pivot),
  tek PhysicsWorld, kupler (gorsel donusu belli eden beyaz isaret piece'i),
  attach/preview/attach API. Kupun MMB donusu artik body.orientation.
- [x] `GameCore/car_parts.py`: gorsel sase + tampon, kaput, koltuk, direksiyon,
  kolon, sol/sag kapi (menteşe pivotu), on/arka cam; her parca fizik objesi + attach.
- [x] Grabber: MMB kuaterniyon rotasyon; tutulan parca attach noktasina bakinca
  `attach_ready`; yesil outline preview (`PropField.draw_preview`); F tap = TAK,
  F basili = firlat. Mesafe/aci kosulu (7m, ~31°).
- [x] TestScene: CarParts yukleme/cizim, preview cizimi, "[F] TAK" ipucu.
- Not: 55 dosya derlendi; kuaterniyon/angular ve attach akisi test edildi.
  Carpisma sekli hala AABB (donmus kutu gorsel doner, kutu OBB degil). Pencere gorseli dogrulanmadi.

## Son isler 6 (2026-12-11 gece) - subagentli profesyonel araba + dogrulama

- Orkestrasyon: iki general subagent paralel calisti (biri yalnizca `car_parts.py`,
  digeri yalnizca `grabber.py` + `props.py`). Sonra ana ajan birlestirip duzeltti.
- `GameCore/car_parts.py`: ~70 parcali sase (undertray, rocker, fender, valance,
  hood bay, cowl, roof, A/B/C pil, quarter panel, trunk, grille, far/stop, ayna, egzoz,
  jant/disk, teker ustu arch) + 11 sokulebilir parca (tampon, kaput, koltuk, direksiyon,
  kolon, sol/sag kapi, sol/sag cam, on/arka cam). Tek `_D` boyut tablosu, parca kokeni =
  attach, pivot 0 → takinca bosluksuz oturuyor. Renk/malzeme parlakligi iyilestirildi,
  cam cerceveleri krom, jant dome, teker arch trim.
- `GameCore/props.py`: yesil onizleme = yari saydam hayalet + tel kafes + AABB outline
  (`Drawing.line_3d`). Attach/preview API korunuyor.
- `GameCore/grabber.py`: TLDR cila (yumusak spring, hiz siniri, MMB quaternion,
  scroll clamp, F tap/tut firlat, attach onceligi). Attach: <=7m ve aci kosulu.
- Gorsel dogrulama: gizli raylib penceresinde off-screen render alindi.
  `screenshots/car_front34.png`, `car_front.png`, `car_rear34.png`, `car_side.png`.
  Duzeltmeler bu goruntulere gore yapildi (parlaklik, krom cam, teker hub, arka tampon,
  trunk hizasi, pil tasmasi, kolon yuksekligi, teker arch).
- 55 dosya derlendi; `GameCore.*` import ok. Hala AABB collider (OBB yok).

## Son isler 7 (2026-12-14) - menteseli kapi/kaput + yakit

- [x] `GameCore/interact/` paketi: `hinge.py` (HingedPart: kritik sonumlu yay,
      yumusak aci siniri, kuaterniyon, ray isabet kutusu), `dragger.py`
      (TLD sol tik surukleme + fare deltasinin mentese tegetine projeksiyonu),
      `fuel.py` (40 L depo, 10 L bidon, kapak toggle, 4 L/s aktarim),
      `selftest.py` (`python -m GameCore.interact.selftest`, raylib'siz).
- [x] `GameCore/car_parts.py`: 11 sokulebilir parca kimliklendirildi
      (door_left/door_right/hood/windshield/...); `hinges` = 2 kapi (Y, 0..80),
      kaput (X, 0..65), fuel_cap (Y, 0..70, sondurulemez). `set_hinge_angle`,
      `hinge_from_hit`, `update_hinges`; takili parca attach'i pivot etrafinda
      doner, sokukken sifirlanir. Depo kapagi arka sag yanda kucuk krom kutu.
- [x] `AnomalyEngine/wrappers/input.py`: `primary_click_pressed/down` eklendi.
- Test: interact selftest 7/7 + CarParts stub dogrulamasi + `compileall` gecti.
  Entegrasyon (TestScene/DriveScene) yapilmadi; sahne her karede
  `car_parts.update_hinges(dt)` cagirmali.
- Not: `AnomalyEngine/materials` <-> `wrappers/csg_model` dairesel importu
  onceden var (bu isin kapsami disinda). Carpisma hala AABB.

## Son isler 8 (2026-12-14) - TLD baslangic sahnesi + DriveScene

- [x] `GameCore/structures/start_area.py` (yeni): `StartArea` — ev + garaj + avlu
  yerlestirmesi; yol referansi `Road.center_x(0)`; ev/garaj +X (yol) yonune bakar.
  Garaj icinde araba govdesi ve 11 parca icin `part_spots` (duvara yasli/acik
  kuaterniyonlar), `player_spawn`, `fuel_can_spot`, `garage_interior`,
  `floor_height` (garaj 0.30 / ev 0.35, disarida 0).
- [x] `GameCore/screens/drive_scene.py` (yeni): `DriveScene` — ChunkManager +
  StartArea + PropField (kupler kapali) + CarParts + Grabber + Dragger +
  FuelSystem + Character + Camera3D. FPS/3. sahis + zoom TestScene'den uyarlandi.
  Ekran merkezi ray 0.08 m adim / 3.4 m: mentese isabeti Dragger/Fuel'e verilir
  (Fuel kapak toggle once). Garaj tabani icin statik AABB destek; parcalar
  `teleport_item` ile spot'larina tasinir. HUD: crosshair, TUT & CEK, yakit
  cubugu, DEPO x/40 L, kapak/aktarim, FPS, kontroller. ESC -> "back".
- [x] `GameCore/menu.py`: "test" kaydi yerine "drive" + `switch("drive", ...)`;
  `test_scene.py` silinmedi, sadece kullanilmiyor.
- [x] `GameCore/character.py`: `update(..., ground_y=0.0)` + `reset(ground_y=0.0)`;
  inis/ragdoll zemini parametreye bagli (eski cagrilar bozulmadi).
- [x] `GameCore/props.py`: `PropField(spawn_cubes=False)`; `pick` statik govdeleri
  atlar (garaj tabani tutulamasin).
- [x] `GameCore/car_parts.py`: `item(part_id)` + `teleport_item(part_id, pos,
  orientation=None)` (hiz sifirlama + body.teleport).
- [x] `GameCore/world/sky.py`: sis yogunlugu 0.0018 -> 0.00009 (dist^2 formul;
  eski deger 30 m'de %80 sis yapiyordu).
- Dogrulama: `compileall` temiz; csg (4/4), interact (7/7), world selftestleri
  gecti. Gizli pencere + RenderTexture ile `screenshots/drive_house.png`,
  `drive_garage.png`, `drive_road.png` alindi ve incelendi.
- Bilinen sinirlar: garaj/ev duvarlari ve sase icin fizik collider yok (oyuncu
  icinden gecebilir); parca donusu gorsel, carpisma AABB; arac surusu yok.
- Sonraki: tekerlek/suspansiyon ve arac fizigi; parca takma akisinin oyun ici
  testi; duvar collider'lari.


## Dalga A1 (2026-12-14) - Vehicle + yakit varsayilani + siki attach outline

- [x] `GameCore/vehicle.py` (yeni): `Vehicle` — car_parts + kendi `FuelSystem`
  (varsayilan 2.5 L); `id`, `car_parts`, `fuel`, `tank_position`, `update`
  (fuel + update_hinges), `draw`, `aim_score`, static `aimed` (<=4 m, dot>=0.985).
- [x] `GameCore/interact/fuel.py`: varsayilan `level` 0.0 -> 2.5.
- [x] `GameCore/grabber.py`: yesil attach onizlemesi sikilastirildi
  (<=4.5 m, <6 deg, isin sapmasi <0.35 m, soket normali kameraya donuk).
  Eski 7 m / ~31 deg kosulu kaldirildi.
- [x] `GameCore/props.py`: `preview_target` artik `normal` iceren kopya doner
  (`attach["normal"]` yoksa yonelime gore +Z); `draw_preview` imzasi ayni.
- [x] `GameCore/vehicle_selftest.py` (yeni): 5/5 PASS; `compileall` temiz;
  interact selftest 7/7 (regresyon yok).
- Bilinen sinir: mevcut CarParts attach yonelimi identity -> varsayilan soket
  normali +Z; gercek yon icin A2/C `attach["normal"]` vermeli.

## Dalga C (2026-12-14) - DriveScene entegrasyonu + texture + FPS

- [x] `GameCore/screens/drive_scene.py` kablolama:
  - `CarParts(origin=start_area.car_origin, yaw_deg=start_area.car_yaw)`; arac
    garajda onu cikisa bakiyor.
  - `Vehicle("garage_car", car_parts)` + `_vehicles`; yakit artik `vehicle.fuel`
    (sabit `_fuel` referansi ayni nesneyi gosterir). Kare basina tek
    `vehicle.update(dt, hit, lmb_down, lmb_pressed)` (fuel + update_hinges);
    ayri `car_parts.update_hinges` kaldirildi.
  - `HouseDoors(surface, house_origin, house_yaw)` yuklenir/cizilir/update edilir;
    `CompositeHingeProvider([car_parts, house_doors])` + `Dragger(hinge_provider,
    reach=3.4)`. `_hinge_hit` 0.15 m adim, 3.4 m erisim, takili olmayan araba
    parcalarini atlar (fuel_cap haric).
  - `_build_colliders`: `start_area.colliders()` + `vehicle.chassis_collider()`;
    `Character.update(..., colliders=...)`.
  - Jelibon kol: 3. sahiste Dragger `arm_target()` noktasina karakter rig'i uzanir;
    FPS'te `Grabber.draw(camera, reach_target=...)` (tutulan esya oncelikli).
  - Yakit HUD: sabit panel kaldirildi; yalnizca `Vehicle.aimed` (<=4 m, ~10 derece)
    depo kapagina bakinca "ARABA-1 DEPO x.x / 40 L" + capak/aktarim + bidon satiri.
  - HUD kontrol satirlari: ev/depo kapilari ve "DEPOYA BAK = YAKIT" ipucu.
- [x] Texture baglama (`CsgModel.build(..., albedo=...)`, goreli yollar):
  - Ev: wood_wall (wall/trim/wall_inner), stone_base (foundation), roof_tile,
    floor_wood (floor/furniture), door_wood (door); glass duz renk.
  - Garaj: metal_panel (wall/roof/trim/metal), stone_base (floor), wood_wall (wood);
    rubber/barrel duz renk.
  - `HouseDoors` kanatlari `door_wood.png` dokusuyla (trim duz renk).
- [x] FPS iyilestirmeleri:
  - `chunk_manager`: kameraya gore arkada kalan chunk'lari ve >220 m'yi cizmez;
    gorunur chunk'lar uzaklik sirali cizilir; kare basina 1 chunk yukleme kuyrugu korunur.
  - `cactus`: >60 m kaktusler tek govdeli dusuk-poly LOD cache'i (5 varyant x 3 boy korunur).
  - `powerlines` + chunk manager: >120 m tel parcalari cizilmez (direkler kalir).
  - `AnomalyEngine/wrappers/csg_model.py`: ayni renk+doku gruplari tek Model'de
    birlestirilir (draw call + doku yukleme azalir).
  - `AnomalyEngine/logging_manager.py`: logger seviyesi artik INFO varsayilan;
    debug kayitlari yalnizca BTR_LOG_LEVEL=DEBUG iken uretilir (sicak cizim yolu ~6x hizlandi).
  - `SurfaceShader`: ayni kamera konumu/materyal degerleri icin uniform tekrar yazilmaz.
  - `Drawing.lines_3d`: teller ve kuru otlar tek rlgl cizgi batch'inde.
- [x] `_dispose_world`: dragger release, house_doors/vehicle/car_parts/props/start_area/
  chunk unload; provider/colliders/aimed_vehicle referanslari temizlenir (cift unload yok).
- [x] Dogrulama: compileall temiz; csg 4/4, interact 11/11, world 7/7, vehicle 5/5,
  car_symmetry 40, colliders 6/6; `python main.py --selftest` -> selftest-ok.
  Gizli pencere smoke: load + on_enter + 10 kare update/draw; Dragger ev kapisini
  hedefliyor; Vehicle.aimed depoya bakinca araci seciyor.
  FPS: 1280x720 gizli pencerede 120 kare ortalama ~8.5 ms (~118 fps; draw ~6.6,
  update ~1.8; makine yukune gore 70-120 fps arasi olculebilir). Ekran goruntuleri:
  `screenshots/drive_house.png`, `drive_garage.png`, `drive_road.png`,
  `drive_interior.png`, `drive_fuel.png`.
- Bilinen sinirlar: arac surusu/tekerlek yok; collider yalnizca XZ itme (AABB);
  chunk gorunurluk yaricapi 3x3 oldugundan 220 m siniri pratikte devreye girmez;
  teller duz cizgi (kalmlik yok).

## Son isler 9 (2026-12-14) - menteşe sürtünmesi + ev girişi

- [x] Menteşeler artık bırakınca kendi kendine kapanmıyor: HingedPart.update
  hedef yokken yay uygulamıyor, sadece sürtünmeyle hızı sönümlüyor; açı korunuyor.
  elease() açıyı bırakır. Depo kapağı toggle hedefi kullandığı için aç/kapa aynen.
- [x] Dış kuvvet: HingedPart.apply_external(delta) + pply_external_impulse(v);
  yeni GameCore/interact/push.py (push_hinges) yürüyen karakter kapı/kaputa
  çarpınca tork yönünde itiyor. DriveScene her karede çağırıyor (elde tutulan
  menteşe atlanır). Kapı/kaput artık dış kuvvetle kapanabiliyor.
- [x] Ev girişi düzeltildi: StaticColliders.resolve_circle(..., y, height) dikey
  aralık filtresi; kapı üstü lento/pencere üstü kutular geçişi kapatmıyor.
  Character.update zemin Y'sini geçiriyor. Ev/garaj kapılarından geçiş test edildi.
- [x] Ev ön kapısı başlangıçta 62° aralık (HouseDoors), içeri giriş kolay.
- Testler: interact 12/12 (sticky + dış kuvvet + push), colliders 6/6,
  csg 4/4, world 7/7, vehicle 5/5, car symmetry 40/40, main.py --selftest ok.

## Dalga A2 (2026-12-14) - dunya silme + onay popup

- [x] `GameCore/world_store.py`: `delete(name: str) -> bool`; create ile ayni sanitize
  ve yalnizca `saves/*.btrw` yolu. Yoksa/silinemezse False + WARNING, basariliysa True + INFO.
- [x] `GameCore/screens/worlds_screen.py`: GERI yaninda SIL butonu (dunya yoksa pasif);
  modal onay popup'i (karartma + panel + "'<ad>' silinsin mi?" + EVET/HAYIR).
  Popup acikken alttaki etkilesim/yazma bloke; ESC yalnizca popup'i kapatir;
  EVET -> delete + liste yenile + secim kelepce; HAYIR -> kapat.
- [x] Dogrulama: gecici kokte create/list/delete/list + traversal reddi; gizli pencere
  smoke (SIL -> popup -> HAYIR/ESC/EVET, bos listede pasif); `compileall` temiz;
  `GameCore.menu` import ok. Popup ekran goruntusu incelendi.
- Bilinen sinir: ayni adli ikinci kayit (`Ad_2.btrw`) adla silinirken ilk dosya hedeflenir;
  dosya adi elle degistirilmis kayitlar adla silinemez.

## Dalga B2 (2026-12-14) - attach onizleme rotasyon + gorunurluk

- Kok neden: hayalet zaten `attach` transformuyla ciziliyordu; yanlis rotasyon
  izlenimi veren sey **hedef kutusunun** dunya eksenlerine hizali (donmez) AABB
  olmasiydi. Ayrica 6 derece / 0.35 m esikleri parca merkezine tam nisan
  gerektirdigi icin dogru bakista cogu zaman cikmiyordu.
- `GameCore/props.py`: `_item_transform` + `_attach_transform`; `draw` ve
  `draw_preview` ayni transform kaynagini kullanir (position/orientation/pivot).
  `_draw_target_box` artik attach kuaterniyonu ile donen 12 kenarli kutu cizer
  (`Drawing.lines_3d`, tek batch).
- `GameCore/grabber.py`: `_ATTACH_REACH=4.5`, `_ATTACH_MIN_DOT=0.985` (~10°),
  sapma `max(0.35, distance * tan(10°))`; normal kameraya donuk olmali.
- `GameCore/car_parts.py`: `attach_data(spec)` eklendi; `load` ve testler ayni
  dunya attach/normal verisini kullanir (davranis degismedi; orientation zaten
  dogruydu, 13 parca icin dogrulandi).
- `GameCore/attach_preview_selftest.py` (yeni): 49 kontrol; yaw 0/90, sol/sag
  kapi, kaput, motor, radyator, tampon, camlar, koltuk, aku; 9°/12°, 4.4/4.6 m,
  ters normal, takili-onizleme transform esitligi.
- Dogrulama: compileall temiz; yeni selftest 49/49; interact, car_symmetry (68),
  vehicle (5), colliders (6) temiz.
- Gorsel: `screenshots/attach_preview.png` (takili vs hayalet yan yana),
  `screenshots/attach_preview_aim.png` (tam bakista yesil tel kafes + hedef
  kutusu). Gecici render betigi silindi.
- Bilinen sinir: hedef kutusu fizik AABB'sini kullanir (cam/cerceve tasmasi
  kutuya dahil degil); onizleme isin engeli (occlusion) kontrol etmez.

## Dalga C2 (2026-12-14) - netcode iskeleti (faz 1)

- [x] `AnomalyEngine/net/` (yeni, saf Python, raylibsiz):
  - `messages.py`: `InputCommand`, `BodyState`, `Snapshot` (dataclass) +
    `to_dict/from_dict` ve `serialize/deserialize` (test icin dict).
  - `loopback.py`: `Loopback` + `Endpoint`; server/client ayri uclar, iki yonlu
    kuyruk, thread yok, gecikme 0.
  - `server.py`: `GameServer(props, tick_rate=60)` — `submit`, `step`, `snapshot`,
    `attach_transport`, `close`, `run`; her komut icin `props.step(dt)`;
    `snapshot` tum dinamik govdeler + `attached` haritasi (`item.attached`);
    tick/snapshot sayaci DEBUG seviyesinde loglanir.
  - `client.py`: `GameClient(transport)` — `send_input`, `receive`, `apply`;
    attached haritasi okunur/raporlanir; tutulan (`held`), statik ve attached
    govdeler teleport EDILMEZ.
  - `selftest.py`: `python -m AnomalyEngine.net.selftest` — 6/6 PASS
    (loopback turu, mesaj dict turu, yer cekimi y=0.348, determinizm,
    client.apply atlama kurallari, server.run + transport).
- [x] `GameCore/screens/drive_scene.py`: `_build_world` sonunda Loopback +
  `GameServer(self._props)` + `GameClient`; `update` sonunda `_step_net`
  (input -> server.run -> snapshot -> apply); eski `self._props.step(dt)`
  kaldirildi; `_dispose_world` server/client/loopback referanslarini kapatir.
  Mentese/yakit/attach/grab mantigi istemcide kalir (faz 1).
- Dogrulama: `compileall` temiz; net 6/6, interact 12/12, colliders 6/6,
  vehicle 5/5, car_symmetry 68, world 7/7, csg 4/4;
  `python main.py --selftest` -> selftest-ok. Gizli pencere smoke:
  load + on_enter + 30 kare update/draw hatasiz; bidon konumu
  (-8.873, 0.238, -9.000), snapshot 14 govde / 14 uygulandi.
- FPS (1280x720 gizli pencere, 120 kare): tekrarlar arasi ortalama
  ~10.4-14.5 ms (draw ~9.2-13.3 ms, update ~2.2-3.6 ms; makine/draw
  dalgalanmasi). Net katmani izole olcum: server ~0.03 ms + client ~0.03 ms;
  A/B update: net 2.38 ms / eski dogrudan step 2.22 ms (~+0.15 ms).
- Bilinen sinir: server/client ayni surecte ayni `PropField`'i paylasir;
  snapshot aktarimi faz 1'de ayni sozlesmeyi kurar. Ayrik istemci,
  interpolasyon ve authoritative menteşe/yakit faz 2'de.

## Dalga D1 (2026-12-14) - Blender araba GLB entegrasyonu

- [x] `AnomalyEngine/wrappers/model.py`: `ModelInstance.draw_rotated` (kuaterniyon+pivot,
      `draw_model_ex`), `draw_wires_rotated` (`draw_model_wires_ex` varsa; yoksa tintli
      `draw_rotated` + uyari), `bounds()` (yerel mesh bbox), `triangle_count`.
- [x] `GameCore/car_parts.py`: GLB modlari. `_PieceSpec`/`_PartSpec.model_path`,
      `part_local_bounds` (GLB accessor bbox, raylibsiz), `PartMesh` adaptoru
      (`draw_rotated/draw_wires_rotated/unload`, idempotent unload, model-yerel
      offset/scale). Govde `body.glb`, arka tampon `bumper_rear.glb`, 4 tekerlek
      `wheel.glb` (sol Ry180 aynali), yakit kapagi `fuel_cap.glb` (x offset -0.048).
      13 parca tek GLB; attach/acilar/normaller korundu.
- [x] Tekerlek API: `CarParts.wheels` -> `Wheel(name, side, front, axle,
      local_position, position, radius, width)`; tekerlekler sokulemez.
- [x] Ince ayar: door olcek (1,1.10,1) offset (0,0.106,0) + half_y 0.32 (yeni govde
      acikligi 0.58..1.48); windshield (1,0.85,1) offset -0.01; rear_glass (1,0.87,1);
      hood offset -0.04; bumper offset -0.08; radiator (1,0.88,1) offset -0.03 (hortum
      kaputun altinda kalir); seat offset -0.13; battery offset -0.055; engine +0.02;
      steering_wheel Rx(-20), steering_column Rx(50) + dikey offset.
- [x] `GameCore/structures/start_area.py`: spot yaricap/duvar kelepcesi GLB
      `part_local_bounds` + fizik `half` birlesimiyle; spotlar ayni.
- [x] Testler: `car_symmetry_selftest` GLB model eslemesi/aynalama (90 kontrol);
      `attach_preview_selftest` 49/49; diger selftestler + `main.py --selftest` temiz.
- [x] Gorsel: `screenshots/blender_car.png`, `screenshots/blender_car_garage.png`,
      `screenshots/blender_fuel_cap.png` (kapali/acik). Render betigi silindi.
- Bilinen sinir: body.glb kaplama kabugu (ic bosluk yok) oldugundan koltuk/motor/
      radyator/aku yalnizca govde ustunde/garajda gorunur; `steering_column.glb` topuz
      parcasi modelde milden ayrik; carpisma hala AABB; tekerlekler sokulemez.

## Dalga E (2026-12-15) - cam saydamligi + surus + dagilma + arac ici kamera

- [x] `tools/split_glass.py`: GLB'lerden `glass` primitiflerini ayri GLB'lere cikarir:
  `windshield_glass.glb`, `rear_glass_glass.glb`, `door_left_glass.glb`, `door_right_glass.glb`.
  `GameCore/car_parts.py` bu parcalari `Piece(transparent=True)` + yari saydam
  Material(base_color=(118,178,214,46), metallic=0.60, roughness=0.06) ile yukler.
- [x] `AnomalyEngine/wrappers/drawing.py`: `begin_blend_alpha` / `end_blend_alpha`.
  `GameCore/props.py`: `Piece.transparent`; `PropField.draw` once tum opak parcalari,
  sonra saydam camlari alfa karisimiyla cizer (cam arkasindaki ic mekan gorunur).
  Onizleme hayaleti de alfa karisimli.
- [x] `GameCore/car_parts.py` ic mekan (gorsel `_build_interior`/`_draw_interior`):
  simetrik torpido, ikiz guneslik, tavan tutamaklari, torpido gozu/alt paneller,
  merkezde dikiz aynasi + orta konsol + vites kolu + el freni, iki kadran
  (hiz 0-180 km/h, devir 0-6000 rpm ibreleri `set_dashboard` ile canli) ve
  pedallar. Direksiyon janti `set_steering` ile gorsel doner.
- [x] `GameCore/car_parts.py`: `set_pose(pos, yaw, pitch_deg=0, roll_deg=0)` gorsel
  govde yatisi/dalma; `rotation` property; `install_all()` (baslangicta arac tam
  monte ve suruse hazir); `detach_part`, `detach_on_crash(impact_mps, forward,
  right)` (parca `fragility` esigi km/h: cam 9, tampon 14, kaput 16, kapilar 20,
  radyator 22, aku 24, koltuk 28, kolon 28, direksiyon 30, motor 45); kopan parca
  hiz + yukari + yana savrulur, serbest fizik govdesi olur, F ile geri takilir.
- [x] `GameCore/props.py`: `PropField.detach(body)`.
- [x] `GameCore/car_physics.py` yukseltildi: yumusak direksiyon (donus 3.5/s,
  toparlanma 5.5/s), yana kayma/drift (`lateral_speed`, tutus 10/s, el freni 1.4/s),
  govde roll/pitch (viraj yatisi, gaz/fren dalma, zemin egimi; yumusatilmis),
  `forward/right/velocity_vector`, `consume_impact()` carpisma siddeti.
  Eski API/alanlar korundu.
- [x] `GameCore/drive_control.py` (yeni, saf Python): `DriveControl` - I atesleme,
  otomatik vites (2600 rpm buyut, 800 rpm kucult; dururken S basili tut = R,
  R'deyken W basili tut = 1), manuel UP/DOWN mudahalesi (1.2 s cooldown),
  direksiyon janti yoksa direksiyon tutmaz, HUD icin mesaj/display.
- [x] `GameCore/vehicle.py`: `update_drive` her karede parca durumunu yeniler,
  motor/vites/fizik/teker/mentese/gosterge panelini surer, carpismada
  `detach_on_crash` cagirir; `set_parts_from_car_parts` motor kopunca durur.
- [x] `GameCore/colliders.py`: `add_box` indeks doner, `update_box`, `without(skip)`
  canli gorunumu. `AnomalyEngine/wrappers/input.py`: throttle/brake/steer_axis/
  handbrake/ignition/shift_up/shift_down.
- [x] `GameCore/screens/drive_scene.py`: baslangicta `install_all()`; araba
  collider'i her karede arac pozuna tasinir, fizik `without([car_box])` kullanir;
  `_update_driving` surucu koltugunda DriveControl, bostayken el freni; karakter
  koltuga senkron; koltuk kameralari V ile: COCKPIT (araba ici, FOV 68, araca
  sabit, fare relatif bakis), HOOD (kaput uzeri), CHASE (takip); koltukta
  crosshair/grabber kolu gizli; yeni surus HUD'u (hiz, vites, devir cubugu,
  yakit, motor sicakligi/hararet, mesaj/ipucu, kontrol satiri).
- [x] Test: `GameCore/drive_selftest.py` 3/3 (auto vites ileri/geri, 12/25/60
  km/h kopma, cam/simmetri). Tum eski selftestler + `main.py --selftest` gecti.
  Gizli pencere smoke (koltuk kameralari + cikis) ve surus simulasyonu: garajdan
  cikis, 0-80 km/h, fren; duvara 12 km/h carpma -> on cam + arka cam koptu.
