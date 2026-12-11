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

