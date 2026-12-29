# Dustbound 0.5.0 · Çöl Yolculuğu

Beyaz mermerli tamirhanede dorsesiz Bozkır 630 çekicini topla, depoyu doldur ve çöl yoluna çık. Tek başına ya da aynı yerel ağda toplam 2–8 kişi oynayabilirsin.

## Taşınabilir Windows paketi

[**Dustbound-0.5.0-Okul-Windows.zip**](https://github.com/anomalydevv/Beyond-The-Road/releases/download/v0.5.0/Dustbound-0.5.0-Okul-Windows.zip) arşivini tamamen çıkarıp **Baslat.cmd** dosyasını aç. 64 bit Windows 10/11, OpenGL 3.3 ve kullanıcı klasörüne yazma izni gerekir. Python ve oyun kitaplıkları `runtime` içinde gelir. Oyun çevrimdışı çalışır. Yeni sürümleri almak için internet gerekir. Düşük donanımda 960 × 540 ve düşük grafik düzeyini seç.

**Yerel ağ** ekranında herkes farklı isim kullansın. Bir kişi **Yeni oda aç** ile kapasiteyi seçip oyunu başlatsın. Diğerleri **Oda ara** ile odayı seçip katılsın. Oda listede çıkmazsa oda sahibinin Esc ekranındaki aynı ağa ait IP adresini **Sunucu IP adresi** alanına yaz. Okulun cihazlar arası bağlantıya izin vermesi gerekir. Herkes 0.5.0 kullanmalı.

- **M** yalnızca oda sahibinde çalışır. Önce taşınacak oyuncuyu, sonra hedefi seç. Hedef olarak kendini veya başka birini seçebilirsin. Eldeki eşya geride kalır. Araç taşınmaz.
- **E** ile baktığın araca boya veya kapı çıkartması uygula. Sprey tek kullanımda takılı gövde parçalarını boyar. Çıkartma sökücü deseni kaldırır. Bu malzemeler yeni duraklarda da bulunabilir.
- Eşya taşırken aynı yöne hızla dön. Güç göstergesi sarıya döndüğünde **G** ile bırak. Eşya dönüş yönüne doğru savrulur. Durduğunda güç azalır. **Shift + G** düz fırlatmayı sürdürür.

## Otomatik güncelleme

0.4.0 ve daha eski paketlerde güncelleyici yok. İlk geçişte yukarıdaki Windows paketini yeni bir klasöre çıkarıp **Baslat.cmd** dosyasını aç. Eski kayıtların aynı kullanıcı klasöründe kalır.

- Windows'ta her açılışta [GitHub sürümleri](https://github.com/anomalydevv/Beyond-The-Road/releases) kontrol edilir. Yalnızca daha yeni kararlı sürümün Windows paketi indirilir. Geliştirme dalındaki değişiklikler ve ön sürümler kurulmaz.
- Yeni bir paket varsa videolu Raylib penceresinde indirme miktarı, hız ve kurulum aşaması görünür. **Esc** ile bu kez kullandığın sürümü açabilirsin. Hata durumunda **Enter** yeniden dener. İnternet yoksa oyun kurulu sürümle devam eder.
- Güncelleyici dosya boyutunu ve GitHub'ın sağladığı SHA-256 değerini karşılaştırır. Bu değer, paketin indirme sırasında değişip değişmediğini kontrol eder. Yeni kopya `%LOCALAPPDATA%\Dustbound\versions` altında ayrı bir klasöre kurulur. Ana menü çizildiğinde güncelleme etkinleşir. Sonraki açılışlarda aynı **Baslat.cmd** dosyasını kullan.
- Yalnızca klasördeki kopyayı başlatmak ve ağ kontrolünü atlamak için `Baslat.cmd --offline` veya `python main.py --offline` kullanılabilir. K ile açılan test menüsü kaldırıldı. Boya ve çıkartmaları yol üzerindeki duraklarda bulabilirsin.

## Sürüş ve hava durumu

- **Tab** ile mini haritayı aç veya kapat. Kuzey üstte kalır. Yeşil ok yönünü, turuncu kareler diğer araçları, mavi noktalar arkadaşlarını gösterir. Haritada garajı, durakları ve çekiciye bağlı olmayan dorseleri görebilirsin. Araçtayken 540 m, yayayken 270 m çevren görünür.
- **P** yaya durumunda servis listesini ve parça etiketlerini, araçta motor bilgilerini ve tuşları gösterir. Normal sürüşte hız, vites, yakıt, sıcaklık ve kilometre sağ altta kalır.
- **J** ile geniş dikiz görüntüsünü aç. Geri viteste görüntü otomatik açılır. Çizgiler düz zeminde aracın veya bağlı dorsenin genişliğini gösterir. Dorse takılıysa kamera arka kapının ötesine geçer. Boşa veya ileri vitese döndüğünde önceki ayna seçimin geri gelir.
- Her koltuktan **Boşluk** ile el frenini çekebilirsin. Herkes tuşu bırakınca fren çözülür. Gazı, direksiyonu ve vitesi sürücü yönetir.
- Bulutlar yaklaşırken görüş azalır. Yağmur başladığında ön cam silecekleri otomatik çalışır. Fırtınada yıldırım, yan rüzgâr ve daha yoğun yağış görülür. Asfalt kuruyana kadar fren mesafesi artar. Kayıt açıldığında ve arkadaşların katıldığında aynı hava devam eder.
- **Sirok GT** iki koltuklu, altı ileri vitesli bir V8. İlk iki duraktan sonraki, sağlam bir araç bulunabilen her yeni durakta **%5** olasılıkla çıkar. Önceden ziyaret edilen duraklarda araçlar değişmez.

## Dorse, market ve şalter

- **B** ile inmeden önce dur. Kapın kapalıysa ilk basışta açılır. Açılınca tekrar **B** ile koltuğunun yanından in. Sökük kapıdan doğrudan inebilirsin.
- Beyaz dorsenin arka yanından **H** ile rampayı aç ve rampanın alt ucundan yukarı yürü. İçeride **G** ile eşya bırakabilirsin. Rampa üzerinde oyuncu varken kapatma ve içeride biri varken araç yükleme engellenir.
- İlk benzinlikte (yaklaşık 420 m) ve mola tesisinde açık girişten markete gir. Tezgâhta **E** ile alım satım yap. Her oyuncu 800 TL ile başlar. Satın alınan ürün eline gelir. **G** ile bırakıp yeni bir ürün alabilirsin.
- **V** yüzeye hizalamayı açıp kapatır. Aracın, dorsenin, duvarın veya zeminin yüzeyine bak. Hizalama basitleştirilmiş çarpışma kutularını kullanır. Sağ fare basılıyken yatay ve dikey hareketle döndür. **Z** ile kaynak yap. Serbest modda havada da sabitleyebilirsin.
- Şalteri ve cihazları ayrı ayrı kaynakla. Elin boşken **X** ile İngiliz anahtarını çıkar. **E** ile önce kapalı şalteri, sonra bağlanacak cihazları seç. Aynı cihazda tekrar **E** bağlantıyı söker. Bağlantı kurma mesafesi 30 metredir. **X** ile anahtarı kaldırıp şaltere bak ve **E** ile aç veya kapat. Araçta **Q** en yakın gövde şalterini çalıştırır.
- Projektör ışık verir. Jet motoru bağlı aracı veya dorsenin çekicisini iter. Silahlar mermi bitene kadar ateş eder. Roket tek kullanımlıktır. Silah ve roketler zombileri etkiler. Boş elle **Z** ile kaynak sökülünce bağlantı da ayrılır.

## Zombiler ve silahlar

Vurulan veya araç çarpan zombi darbe yönüne göre düşer, sopası elinden ayrılır. Düşen beden artık saldırmaz. Fizik hesabı iki saniye sonra durur. Beden zamanla kararır, kurur ve 55 saniyede dağılır. `preview/dusus.mp4` dosyasında son bölüm hızlandırılmıştır.

Tabanca, dürbünlü tüfek ve otomatik silahın elde ve yerde görünen modelleri yenilendi.

## Kaynak paketini Windows'ta başlatma

1. ZIP içindeki **Dustbound** klasörünün tamamını çıkar. `wheels`, `game` ve `assets` klasörleri bir arada kalsın.
2. 64 bit Windows'ta **Python 3.10–3.14** ve OpenGL 3.3 destekli ekran kartı sürücüsü gerekir. Bu bilgisayarda 64 bit Python 3.14 ve Intel UHD ile denendi.
3. **Baslat.cmd** dosyasına çift tıkla. Başlatıcı ilk açılışta yalnızca yerel paketlerden, kullanıcı klasöründe ayrı bir Python ortamı kurar. Yönetici yetkisi istemez. Python zaten kurulu olmalı.
4. **Yeni oyun** ile bir kayıt yuvası seç. Menüde fareyi veya yön tuşları ve Enter'ı kullan.

PyRay kuruluysa proje klasöründe `python main.py` ile de açılır. Paket adı **raylib**, Python içinde kullanılan modül adı **pyray**. İsteğe bağlı elle kurulum için PowerShell komutları aşağıdadır.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheels -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

## İlk sürüş

1. SERVİS yazan kapıya bakıp **E** ile aç. Fareyle etrafına bak. **P** ile parça etiketlerini ve servis listesini açıp kapat.
2. Zemindeki parçaları, tezgâhları, yan odalardaki sandıkları kontrol et. Garajın iki büyük kanadını da ayrı ayrı **E** ile aç. Tekerlekler ve bazı kapılar dışarıda olabilir. Bütün parçalar mevcut, konumları her yeni oyunda değişir.
3. Parçaya bak, **E** ile al ve ortadaki paslı gövdenin yanına götür. Parçaya uygun mavi çerçevenin ortasına bak. Yeşil olduğunda **E** ile tak. Turuncu çerçevede ekrandaki uyarıyı izle. Sol ön yuvaya bir koltuk takarak sürücü yerini hazırla. Motoru, aküyü, radyatörü, dört tekeri ve sürücü koltuğunu tak. Kabin parçaları ve farları da takabilirsin.
4. Yeşil bidonlara bakarak ekrandaki sıvı türünü ve litre miktarını kontrol et. Doğru kapağa nişan alıp **R** ile doldur. Yakıt kapağı çekicinin sağında, arka kapının hemen gerisindedir. Motor yağı ve antifriz önden doldurulur. Kaputu taktıysan önce aç. Antifriz için radyatör, yağ için motor takılı olmalı. E veya R ile akışı kesebilirsin. Hedefi kaybedersen akış durur. Kalan sıvı bidonda kalır.
5. **B** ile bin. **I** (noktasız büyük I) ile motoru çalıştır. **↑** ile 1. vitese geç, **W** ile gaz ver. **C** ile iç ve dış kamera arasında geç. İlk benzinlik, garajdan ileri gidince yolun solunda yaklaşık 420 metre sonra çıkar.
6. **Esc → Kaydet** ile ilerlemeni sakla. Otomatik kayıt yok. Çıkarken **Kaydet ve çık** da kullanılabilir.

## Dorse, yük ve bakım

- Garajdan ileri çıkınca yaklaşık **180 m** sonra sol bankette duran dorsenin biraz önüne geç. **C** ile dış kameraya geç, aynı yöne bakarak geri yanaş. Ekranın altında pim mesafesi **1,42 m** veya altına düşünce dur. Sürücü koltuğunda **R** ile bağla. Ayırmak için durup aynı tuşa bas.
- Yaya olarak dorseye yandan yaklaş. Elindeki parçayı platformun üzerine uzatıp **G** ile bırak. Sabitlendiğinde mesaj çıkar. **E** ile geri al. Eşyalar sürüşte sabitlenir. Yüklerin birbirine çarpması ve istif dengesi hesaplanmaz.
- **Zımpara** ilk garajda sol duvarın ön tarafındaki tezgahta ve yol duraklarında bulunur. Gövdeye veya paslı kapıya, kaputa, bagaj kapağına ya da motora bak. Sol fareyi basılı tut veya **E** ile tek tek sürt. Tam paslı yüzey üç geçişte temizlenir. Zımpara 120 etkili geçişten sonra yırtılır. Bu işlem motor sağlığını değiştirmez.
- Çekici **8 ileri vitesli** ve kendi V8 motoruyla başlar. Kamyonet ve çekicide uyumsuz motor daha çok yakıt tüketir ve güç kaybeder. İlk dört durakta sırasıyla **V4, V8, V12 ve V16** bulursun. Her motor her araç ailesine takılır.  Kontağı kapatıp kaputu aç. Motora bakarak **F** ile sök. Yeni motora yer açmak için elindekini bırak.
- Sert darbeler çarpma yönüne ve hıza göre parçaları koparır. Düşen parçaları tekrar toplayıp takabilirsin. Tekerleklerde çekici ve otomobil ölçüleri farklıdır. Aynı modelin kapı ve camlarını kullan.
- Yeni başlangıç için boş bir kayıt yuvası seç. 0.1 kayıtları mevcut araçlarıyla açılır. Önceden ziyaret edilmiş duraklara yeni malzeme eklenmez. Aynı odadaki herkesin 0.5.0 kullanması gerekir.

## Hayatta kalma ve taşıma

- **Z** ile elindeki parçayı bulunduğu yere sabitle. Araç veya dorse yakınındaysa parça onunla hareket eder. Boş elle parçaya bakıp **Z** ile sök.
- Otomobili beyaz dorsenin arkasında durdur. Aracın merkezi, dorsenin arka kapısından yaklaşık **2–13 m** uzakta ve orta çizginin en fazla **3,8 m** sağında veya solunda olabilir. Yolcular indikten sonra **Y** ile otomatik yükle. Araç açılı durabilir. Vinç kontağı kapatır, aracı hizalayıp sabitler, sürücüyü yan tarafa indirir ve rampayı kapatır.
- Aracı indirmek için dorsenin arka yanında yaya dur. Arkada yer aç ve **Y** tuşuna bas. **H** ile rampayı elle açıp kapatabilirsin. Yaya yüklemede vinç rampayı açık bırakır. Dorse veya yükleme hattında biri varsa vinç çalışmaz. Taşıma tek adımda gerçekleşir.
- **Boşluk** el frenidir. Hızlı giderken direksiyonla birlikte kısa süre kullanarak yanlayabilirsin. Yüksek devirde gazı kesince egzoz patlar. Nadir nitro tüpünü araç yanında E ile tak, gaz verirken N ile kullan. Hararet artınca nitro kesilir.
- Klinik, yıkık ev ve terk edilmiş bina dahil dokuz durak türü var. Konserve veya sağlık kitini alıp **E** ile kullan. Tabanca, tüfek ve tarayıcı sol tıkla ateş eder. Tarayıcı için basılı tut. Silahların mermisi sınırlıdır. İlk benzinlikte tabanca bulunur.
- Can sıfırlanınca, ağır kazada veya yüksekten düşünce **1** son araç, **2** en yakın hayattaki arkadaş, **3** başlangıç evi. Mini haritadaki toplam mesafe yürüyüşü ve araç yolculuğunu kapsar.

## Kontroller

| Tuş | İşlev |
|---|---|
| W A S D | Yürü, sürüşte gaz / sol / fren / sağ |
| Sol Shift, Ctrl, Boşluk | Koş, eğil, zıpla. Ctrl ile açık veya sökülmüş kapıdan yürüyerek gir. Kabinde oturmadan hareket edebilirsin |
| E | Al, tak, kapı veya kapak açıp kapat |
| Sol fare | Nesne al veya bırak. İçeriden veya dışarıdan kapıya bakıp basılı tut. Sola veya aşağı sürükleyerek aç, sağa veya yukarı sürükleyerek kapat |
| Sağ fare + hareket, fare tekerleği | Eşyayı iki eksende döndür, taşıma mesafesini ayarla |
| Sol Shift + G | Nesneyi fırlat |
| R (çekicide) | Dururken dorseyi bağla veya ayır |
| F, G, R | Parça sök, eldeki eşyayı bırak, sıvı doldur |
| B, I, L | Bin veya in, kontak, farlar |
| ↑ ve ↓ | Vites artır veya azalt. Sıra R, N, 1–5. Sirok GT 1–6, çekici 1–8 |
| Boşluk, T | Her koltuktan el freni, durduğunda devrilmiş aracı düzelt |
| C, J | Araç kamerasını değiştir, geniş dikiz görüntüsünü aç veya kapat |
| Tab, P | Mini harita, servis ve sürüş rehberi |
| H, Y | Rampa, aracı vinçle yükle veya indir |
| Esc | Oyun menüsü, kayıt ve ayarlar |

Manuel viteste debriyajı oyun yönetir. Geri gitmek için dur, ↓ ile boştan R'ye geç ve W'ye bas. Otomatik viteste durduktan sonra S ile geri git. **Esc → Ayarlar** içinden şanzımanı, grafik kalitesini, kamera hareketini ve tuşları değiştirebilirsin.

## Arkadaşlarla oynamak

**Kayıtlar → Ağda aç** ile tek oyunculu kaydı boş bir yuvaya kopyala. Oda kapasitesini ve istersen şifreyi seçip **Odayı aç** düğmesine bas. İlk kayıt korunur.

- **Yerel ağ** menüsünden farklı oyuncu adları seçin. Oturumu açacak kişi oda adını, kapasiteyi ve isteğe bağlı şifreyi belirleyip **Yeni oda aç** seçeneğini kullanır. Sunucu sahibi de kapasiteye dahildir. Tüm yeni odalar sekiz koltuklu Bozkır 630 çekiciyle başlar.
- Diğer oyuncular **Oda ara** ile listeden bir oda seçebilir. Alternatif olarak sunucunun Esc menüsünde yazan yerel IPv4 adresi girilebilir. Gerekirse oda şifresini yazıp **Katıl** seçeneğini kullanın. Kişisel hesap şifrenizi kullanmayın.
- Aynı araca **B** ile binin. Boşta olan ilk takılı koltuğa oturursunuz. Sürücü koltuğu doluysa yolcu koltuğu gerekir. Başka otomobilleri yol boyunca bulabilirsiniz.
- **Yalnızca sunucu sahibi** ortak dünyayı kaydeder. Esc, ağdaki dünyayı durdurmaz. Sunucu kapanınca oda kapanır. Kayıtlar menüsünden aynı dünya yeniden açılabilir. Şifre diske yazılmaz, her açılışta yeniden seçilir. Aynı oyuncu adıyla katıldığında kayıtlı konum kullanılır. Ayrılan kişinin elindeki eşya yere bırakılır ve koltuğu boşalır.
- Yalnızca izinli ve güvenilir yerel ağlarda kullanın. Oda keşfi UDP, oyun TCP üzerinden 41738 numaralı bağlantı noktasını kullanır. Cihazlar arası trafiği engelleyen ağlarda tek oyunculu mod çalışmaya devam eder. İnternete açık bir sunucu hizmeti yoktur.

## Kayıt ve sorun giderme

Kayıtlar **%USERPROFILE%\Dustbound\worlds.sqlite**, ayarlar **%USERPROFILE%\Dustbound\settings.json** dosyasındadır. Başlatıcının Python ortamı **%LOCALAPPDATA%\Dustbound\py-env** içinde tutulur. USB belleğe yalnızca proje klasörünü kopyalamak kayıtları taşımaz. Oyun kapalıyken kendi kayıt klasörünü ayrıca yedekleyebilirsin.

- **Motor çalışmıyorsa** aküyü, benzini, motoru ve harareti kontrol et. Motor çalışıyor ama araç gitmiyorsa dört tekerleği ve vitesi kontrol et. Parça sökmek için önce kontağı kapat.
- **Kayıt açılamıyorsa** aynı yuvaya daha önce en az iki kez kayıt yapıldıysa önceki sürümü deneyebilirsin. Bu yedek, veritabanı dosyasının tamamının kaybına karşı koruma sağlamaz.
- **Oyun yavaşsa** Ayarlar'dan **Dinamik çözünürlük** ayarını açık tut ve düşük grafik profilini kullan. Düşük profilde gölge haritası kapanır, aynalar daha düşük çözünürlükte ve daha seyrek yenilenir. Orta profilde dinamik çözünürlük 3B görüntüyü en çok 720p çizer. Yazılar ekran çözünürlüğünde kalır. Pencere modunda çözünürlük değiştirilebilir.
- **Video dosyası yoksa** menü sabit bir çöl resmiyle açılır. Bilgisayarın Python veya uygulama çalıştırma izinleri kısıtlıysa okulun kurallarına uy.
- Bu sürümde asıl keşif alanı yol koridorudur. Yol bölümleri yeniden üretilir. Yol dışındaki uzak kaya ve dağlar dekor amaçlıdır. Marketlere girilebilir. Diğer yan yapılar dışarıdan keşfedilir. Çarpışma ve süspansiyon oyun için basitleştirilmiştir.

## Kaynaklar ve doğrulama

| Konum | İçerik |
|---|---|
| `game/version.py`, `game/updater.py`, `game/update_window.py` | Sürüm numarası, GitHub denetimi ve videolu yükleyici |
| `main.py` | Ekranlar, ayarlar, tuşlar ve ana döngü |
| `game/layout.py`, `game/art.py`, `game/render.py` | Yerleşim, modeller, malzemeler, çevre ve kameralar |
| `game/sim.py`, `game/physics.py`, `game/interaction.py` | Araç davranışı, çarpışma ve nişan kontrolü |
| `game/carry.py`, `game/haul.py` | Taşıma, yük ve dorse bağlantısı |
| `game/lighting.py`, `game/vehicles.py`, `game/landscape.py`, `game/workshop.py` | Işık, pas, araç, çevre ve tamirhane |
| `tools/mannequin.py`, `assets/Mannequin.blend`, `assets/mannequin.json`, `game/actors.py` | Beyaz karakterin Blender kaynağı ve oyun parçaları. Blender zaman çizelgesinde 1. kare referans pozu, 16 yürüyüş, 76 oturma, 101 kavrama, 126 uzanma |
| `game/weather.py` | Kayda ve yerel ağdaki ortak oyun saatine bağlı hava durumu |
| `tools/sport.py`, `assets/SirokGT.blend`, `assets/sport.json`, `game/sport.py` | Spor arabanın Blender kaynağı, oyuna aktarılan parçalar ve geometri yükleyicisi |
| `game/network.py`, `game/storage.py` | Yerel ağ ve sayfalı kayıt yuvaları |
| `assets/Dustbound.blend` | Blender 4.5 ile üretilmiş düzenlenebilir model kopyası |
| `tools/blender_source.py` | Aynı geometriyi Blender'a aktaran araç |
| `preview` | Oyun motorundan alınan görüntüler |

Okul paketinde oyun için gereken model verileri bulunur. Düzenlenebilir Blender dosyaları kaynak klasöründedir. Blender 4.5 kuruluysa `blender --background --factory-startup --python tools/sport.py` komutu hem `SirokGT.blend` hem de `sport.json` dosyasını yeniden üretir. Blender'da elle yaptığın değişiklikleri ayrı adla sakla. Oyun Blender dosyasını doğrudan okumaz.

### Yeni sürüm hazırlama

`game/version.py` içindeki sürümü artırıp Windows'ta 64 bit Python 3.14 ile `python -m tools.portable` çalıştır. `python -m tools.update_check` ile geçici klasöre kurulumu ve ana menüye geçişi dene. GitHub'da aynı kod için `vX.Y.Z` etiketiyle kararlı sürüm oluştur. Oluşan `Dustbound-X.Y.Z-Okul-Windows.zip` dosyasını adını değiştirmeden sürüme ekle. Yayından sonra `python -m tools.update_check --live` komutu güncellemeyi GitHub üzerinden geçici klasörde doğrular.

Proje dizinindeki denemeler için oyunun Python ortamını kullan. **Baslat.cmd --test** gerçek bir gizli PyRay penceresinde geçici kayıtlarla menü, tuşlar, yükleme ve oda açmayı dener. Diğer testler aşağıdadır.

```powershell
python -m unittest discover -s tests -v
python -m tools.walkthrough
python -m tools.endurance
python -m tools.benchmark
python -m tools.scene_benchmark
python -m tools.gallery
python -m tools.road_views 1280
```

Yürüme denemesi karakteri yön tuşlarına karşılık gelen komutlarla hareket ettirir. Uzun yol denemesi araç fiziğini görüntü çizmeden 100 km boyunca çalıştırır. Deneme sırasında sürücü, duraklarda üretilen konservelerle otomatik beslenir. Grafik denemesi 720p gizli pencerede kısa bir sürüşü ölçer. Bu ölçümler okul ağında yapılan bir denemenin yerini tutmaz.

Menü videosu [Mixkit’in çölde pikap çekiminden](https://mixkit.co/free-stock-video/pickup-truck-traveling-through-a-desert-in-an-aerial-shot-41534/) uyarlanmıştır. [Mixkit Stock Video Free License](https://mixkit.co/license/) kapsamındaki bu video menüde sessiz, yatay çevrilmiş ve yeniden boyutlandırılmış olarak oynatılır. Grafik paketi [raylib-python-cffi](https://github.com/electronstudio/raylib-python-cffi) üzerinden kullanılır. Değiştirilmemiş raylib, cffi ve pycparser dağıtımlarının kendi lisansları `wheels` içindeki paketlerde yer alır.