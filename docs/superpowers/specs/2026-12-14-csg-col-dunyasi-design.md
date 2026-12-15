# Çöl Dünyası + CSG Motoru — Tasarım

Tarih: 2026-12-14
Durum: Onay bekliyor
Seçilen yaklaşım: 1 — Tam CSG + chunk dünya

## Neden

Test sahnesi dağınık: 160×160 düz gri zemin, rastgele küpler, bitmemiş araba.
Modeller yalnızca küre/blok/silindirden ibaret olduğu için simetrik ve çirkin.
Hedef: The Long Drive hissinde, düz ve yumuşak bir çölde sonsuz matematik yol,
prosedürel kaktüsler, yamuk elektrik direkleri, TLD tarzı başlangıç evi/garajı,
parçalı araba gövdesi, benzin sistemi ve sol tıkla sürükleyip açılan kapı/kaput.
Bütün bunların düzgün görünmesi için gerçek bir CSG motoru şart (kapı boşluğu,
pencere boşluğu, kaktüs kolları, direk çaprazı hep birleştirme/çıkarma ister).

## Hedefler

- `AnomalyEngine/csg/` altında saf Python CSG motoru; GameCore raylib çağırmaz.
- CSG ile üretilmiş prefablar: kaktüs (5-6 varyant), elektrik direği, ev, garaj, basit eşyalar.
- Sonsuz, seed'li çöl dünyası: chunk tabanlı, düz zemin + hafif kum tepeleri.
- Yol: sinus toplamıyla matematiksel, sonsuz, düz ve pürüzsüz şerit.
- Direkler: yol kenarında, her N metrede, %20'si yamuk rotasyonlu, aralarında teller.
- TLD başlangıç evi: büyük garaj; garaj içinde araba gövdesi; sökülebilir parçalar
  zeminde ve duvara yaslanmış.
- Sol tık basılı tut + fareyi kendine çek = menteşeli kapı/kaput açma (TLD birebir).
- Benzin sistemi: depo, bidon, doldurma, HUD göstergesi.
- Eski TestScene yerine düzenli `DriveScene`; menüdeki OYNA buraya bağlanır.

## Hedef olmayanlar

- Araba sürüş fiziği / tekerlek / süspansiyon (ayrı sonraki aşama; bu plan bitince).
- Çok oyunculu, kayıt yükleme, görev sistemi, ses.
- Gerçek dokular: materyaller düz renk + pürüzlülük/metal değerleriyle.
- Ev içi detay odaları; salon+mutfak hissi verecek birkaç eşya yeterli.

## Kısıtlar

- GameCore asla `pyray` import etmez; mesh yükleme motor katmanındaki sarmalayıcıdan geçer.
- God class yok: CSG, dünya, yapılar, etkileşim ayrı paketler.
- CSG saf Python olduğu için pahalı; kaktüs/direk/ev gibi prefablar **bir kez** CSG ile
  üretilip mesh cache'lenir, sahnede kopya çizilir. Dinamik CSG yalnız kilit anlarında.
- Okul makinelerinde çalışmalı: numpy dışında yeni ağır bağımlılık yok.
- Dünya seed'li olmalı; aynı seed aynı yolu/kaktüsleri/direkleri verir.

## Yaklaşımlar

1. **Tam CSG + chunk dünya (seçildi):** gerçek boolean işlemleri, mesh birleştirme,
   prefab üretimi ve sonsuz chunk'lar. Görsel kalite en yüksek; CSG maliyeti prefab
   cache ile sınırlanır.
2. Hafif genişletme: primitive eklemek, CSG'siz kutu dizimi. Hızlı ama hedef görünüm
   (kapı/pencere boşluğu, kaktüs kolları) elde edilemez.
3. Hazır GLB + kod dünya: Blender zorunluluğu; kullanıcı hedefiyle çelişir.

## Mimari

### 1. CSG motoru — `AnomalyEngine/csg/`

- `brush.py`: `Brush` — convex polyhedron (vertex + plane + face listesi).
  Kurucular: `box`, `cylinder(n)`, `sphere(segments)`, `cone`, `wedge`, `prism`.
  Her brush boyut/konum/rotasyonla üretilir; normaller dışa bakar.
- `clip.py`: plane-polygon kesme (Sutherland–Hodgman), polygon bölme, ters çevirme.
  Kanonik CSG.js algoritması; convex parçalar için kararlı.
- `operations.py`: `union`, `subtract`, `intersect` — BSP yerine sıralı plane-clip
  (az polygon, öngörülebilir maliyet). Sonuç `MeshData`.
- `mesh.py`: `MeshData` (verts, normals, tri indeksleri, grup/materyal aralıkları),
  `merge`, `transform`, flat/smooth normal seçimi, `bounds`.
- `builder.py`: `CsgBuilder` — kolay API: `add_brush(...)`, `cut_brush(...)`,
  `add_box(...)`, `add_cylinder(...)`, sonunda `build(palette)` → `MeshData` + grup renkleri.
- `AnomalyEngine/wrappers/csg_model.py`: `CsgModel` — MeshData'yı raylib Mesh/Model'e
  çevirir, SurfaceShader+Material uygular, `draw(position, orientation/pivot, tint)`.
  Motor katmanı olduğu için doğrudan raylib kullanabilir; GameCore bu sınıfı kullanır.
- `AnomalyEngine/csg/selftest` benzeri test: `--selftest` içine CSG üretim doğrulaması
  eklenir (kutu kes, hacim/üçgen sayısı kontrol et, gizli pencere render opsiyonel).

### 2. Prefablar — `GameCore/structures/`

- `cactus.py`: `CactusFactory` — gövde silindiri + 1–4 dirsekli kol
  (silindir + yatay eklem), hafif konikleşme, dikenler için çok az küçük koni
  (sadece yakın LOD'da; uzakta düz gövde). 5 varyant × 3 boy = 15 mesh cache.
  Renk: koyu yeşil gövde, açık yeşil üst, kahverengi taban.
- `power_pole.py`: Ahşap direk (uzun silindir), 1–2 çapraz kiriş (box), izolatörler
  (küçük silindir), bazen trafo kutusu (CSG cut ile kapak çizgisi).
  Direk mesh'i tek; yamukluk sahnede rotasyonla verilir.
- `house.py`: Ana ev CSG: taban, 4 duvar, çatı (iki eğik panel), kapı boşluğu
  (subtract box), iki pencere boşluğu (subtract), veranda/basamak.
- `garage.py`: Büyük garaj (≈7×6 m, yüksek tavan): duvarlar, geniş kapı boşluğu,
  çatı, iç raflar/tezgah/varil/lastik yığını CSG ile; içeride araba gövdesi durur.
- `yard.py`: Çit parçaları, su deposu, benzin varili, eski lastikler — ev çevresi
  dağınıklığını toparlayan birkaç CSG prop.

### 3. Sonsuz dünya — `GameCore/world/`

- `terrain.py`: Chunk (64×64 m) zemini. Yol koridorunda düzlük; dışarıda 2D value
  noise ile ±0.35 m yumuşak kum tepeleri, yol kenarına doğru sönümlenir.
  Zemin tek geniş quad yerine chunk başına düşük çözünürlüklü grid (≈2 m).
- `road.py`: Merkez çizgisi `x(z) = A1·sin(z·f1) + A2·sin(z·f2 + φ)`, seed'li
  genlik/frekans; türevi alınarak şerit yönü. Genişlik 7 m asfalt + 0.2 m kenar
  çizgisi. Yol mesh'i chunk bazında şerit; zeminin üstünde 2 cm.
  Sonsuz: her iki yönde chunk indeksleri negatif de üretilir.
- `scatter.py`: Deterministik seed grid; kaktüs/kaya/çalı yerleşimi, yola min 8 m,
  eve min 12 m mesafe. Chunk seed = `hash(world_seed, chunk_x, chunk_z)`.
- `powerlines.py`: Direk aralığı ≈35 m, yol kenarından ≈6 m. Her direkte %20 şans
  ile yamukluk (X/Z ekseni ±3–5°); teller iki direk arasında 3 parçalı catenary
  çizgisi (`Drawing.line_3d`, ince). Bazı aralıklarda tel kopuk/ekstra çapraz.
- `chunk_manager.py`: Oyuncu etrafında 3×3 chunk yükler, uzaktakileri boşaltır;
  chunk başına: zemin, yol, yapılar, direkler, teller, yerleşim listesi.
  Tüm çizim `CsgModel`/`Shape` cache'lerinden.
- `sky.py`: Çöl atmosferi: sıcak kum sisi (SurfaceShader `set_fog`), güneş rengi
  ve yönü; gökyüzü için ekstra shader yok, tek renk clear + sis yeterli.

### 4. Başlangıç evi yerleşimi — `GameCore/structures/start_area.py`

- Ev + garaj tek `StartArea` prefabı olarak dünya kökenine (0, 0, 0) yerleşir;
  yol evin önünden geçer.
- Garaj içi: araba gövdesi (`CarParts` şasesi tekerleksiz statik), etrafta
  sökülebilir 11 parça: tampon, kaput, koltuk, direksiyon, kolon, 2 kapı,
  2 yan cam, ön/arka cam. Bir kısmı duvara yaslanmış (dikey rotasyon), bir kısmı
  zeminde/tezgahta.
- Benzin varili ve bidon garaj yanında; depo kapağı araba gövdesinde.

### 5. Etkileşim — `GameCore/interact/`

- `hinge.py`: `HingedPart` verisi: eksen (kapı Y, kaput X), pivot, min/max açı,
  kapanma yayı (stiffness/damping). Parça takılıyken menteşe açısı uygulanır.
- `dragger.py`: **Sol tık basılı + bakılan menteşeli parça** tutulur. Fare delta'sı
  menteşe eksenine projekte edilir; kapıda geriye çekme açıyı artırır (0→80°),
  kaputta yukarı çekme (0→65°). Basılı bırakınca yay kapatır (TLD hissi).
  Açı sınırına gelince hafif direnç. Crosshair hedefi kapı/kaput ise "TUT & ÇEK".
- Grabber çakışması: sol tık önce menteşeli parçaya bakar; değilse eski F sistemi
  aynen kalır (eşya taşıma değişmez).
- `fuel.py`: `FuelSystem` — depo (40 L), bidon (10 L, tutulabilir), depo kapağı
  (menteşeli küçük kapak, sol tıkla açılır). Bidon depo kapağına yakınken sol tık
  basılı = aktarım (saniyede ~4 L), HUD'da yakıt çubuğu + litre. Depo seviyesi
  sürüş gelene kadar kalıcı değil (sahne ömrü).

### 6. Sahne — `GameCore/screens/drive_scene.py`

- `TestScene` yerine `DriveScene`: karakter, FPS/3. şahıs kamera (mevcut mantık),
  `ChunkManager`, `StartArea`, `CarParts`, `Grabber`, `Dragger`, `FuelSystem`.
- HUD: crosshair, etkileşim ipuçları (TUT & ÇEK / DOLDUR), yakıt çubuğu, FPS.
- `MainMenu._start_game` OYNA → `drive_scene`; TestScene kaydı kaldırılır.
- Eski `TestScene` dosyası silinir; parça kodu (`Character`, `CarParts`, `Grabber`)
  aynen yeniden kullanılır.

## Uygulama sırası

1. CSG motoru (`brush`, `clip`, `operations`, `mesh`, `builder`) + wrappers `CsgModel`.
2. CSG testi: `--selftest`'e üretim/kesme doğrulaması; gizli render ile kutu kesiği.
3. Prefablar: kaktüs, elektrik direği, ev, garaj; mesh cache.
4. Dünya: chunk zemin + matematik yol + scatter + direk/tel + chunk manager + sis.
5. StartArea: ev/garaj yerleşimi + araba gövdesi + parçalar + benzin bidonu/varil.
6. Etkileşim: `HingedPart` + `Dragger` (sol tık sürükle) + `FuelSystem`.
7. `DriveScene` + HUD + menü bağlantısı; TestScene kaldırma.
8. Görsel doğrulama: off-screen ekran görüntüleri (ev, garaj içi, yol, kaktüs,
   direkler); renk/ölçek/hiza düzeltmeleri.

Her adım ayrı dosyalara yazılır; bitince `opencode.md` ve `AI_GUIDE.md` güncellenir.

## Riskler ve çözümler

- **CSG yavaşlığı:** yalnız prefab üretiminde; cache + düşük polygon. Chunk başına
  CSG çalıştırılmaz, sadece mesh kopyası çizilir.
- **Yol/zemin hizası:** yol zeminden 2 cm yukarıda; terrain yol koridorunda düz.
- **Fare çekme hissi:** eksen projeksiyonu + açı kelepçesi + hafif yay; TLD'deki
  "tut ve çek" hissi hedeflenir, hassasiyet ayarlanabilir.
- **Performans:** chunk 3×3, uzak chunk unload; kaktüs LOD (yakın detaylı, uzak düz).
- **Kapsam kayması:** sürüş fiziği, ses, kayıt bu plana girmez.

## Doğrulama

- `python -m compileall` tüm paketler.
- `run.bat --selftest`: CSG üretimi + mevcut shader/model testleri geçer.
- Gizli pencere off-screen render: ev/garaj/yol/kaktüs/direk görüntüsü alınır,
  hizalar ve renkler bu görüntülere göre düzeltilir.
- Etkileşim mantığı birim düzeyinde (açı sınırı, yakıt aktarımı, chunk seed
  determinizmi) küçük bir test betiğiyle doğrulanır.

## v4 (2026-12-14) — onaylanan ek kararlar

- Yakit bari araca ozel: sabit HUD yok; yalnizca depoya bakinca (<=4 m, aci <15 deg)
  o aracin bari gorunur. Coklu arac icin Vehicle soyutlamasi.
- Baslangic benzini 2.5 L.
- Ev ici: TEK oda + depo (yatak, dolap, masa+sandalye, soba; depoda raf/kasa/alet).
  Ev ve depo kapilari menteşeli ve Dragger ile acilir.
- Araba garajda ONU CIKISA bakacak (yaw duzeltmesi).
- CarParts simetrik bastan tasarim (ayna yardimcisi; sol/sag esit).
- Yesil outline yalnizca tam bakista (mesafe+aci+sapma+normal kosullari).
- Mentesede jelibon kol (FPS ve 3. sahis) menteşeye uzanir; TLD: LMB basili +
  fare kapinin yonune; cam parcasi da kapali sayilir.
- Collider: ev/garaj duvarlari, sase, buyuk esyalar; karakter XZ itmesi.
- Pixel-art texture 32x32 baz, nearest filtre, col tonlari; ev/garaj gruplarina baglanir.
- FPS: frustum culling, grup birlestirme, kaktus LOD, uzak tel atlama, Dragger
  orneklemesi 0.15 m.

### Subagent orkestrasyonu
- Dalga A (paralel): A1 Vehicle+yakit+outline; A2 simetrik CarParts+yon; A3 UV+texture+pixel-art.
- Dalga B (paralel): B1 collider+karakter; B2 ev ici+ev kapilari+dragger genelleme+kol API.
- Dalga C (tek): DriveScene kablolama + HUD + FPS + texture baglama + ekran goruntuleri.
- Dosya cakismasi yok: ayni dalgada ayni dosyaya tek ajan; drive_scene.py yalniz C1.
