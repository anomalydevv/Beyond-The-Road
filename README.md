# Dustbound 0.2 · Çöl Yolculuğu

Beyaz mermerli tamirhanede dorsesiz Bozkır 630 çekicini topla, depoyu doldur ve çöl yoluna çık. Tek başına ya da aynı yerel ağda toplam 2–8 kişi oynayabilirsin. Oyun sessizdir.

## Windows'ta başlatma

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

1. SERVİS yazan kapıya bakıp **E** ile aç. Fareyle etrafına bak. **Tab** ile parça etiketlerini ve servis listesini açıp kapat.
2. Zemindeki parçaları, tezgâhları, yan odalardaki sandıkları kontrol et. Garajın iki büyük kanadını da ayrı ayrı **E** ile aç. Tekerlekler ve bazı kapılar dışarıda olabilir. Bütün parçalar mevcut, konumları her yeni oyunda değişir.
3. Parçaya bak, **E** ile al ve ortadaki paslı gövdenin yanına götür. Parçaya uygun mavi çerçevenin ortasına bak. Yeşil olduğunda **E** ile tak. Turuncu çerçevede ekrandaki uyarıyı izle. Sol ön yuvaya bir koltuk takarak sürücü yerini hazırla. Motoru, aküyü, radyatörü, dört tekeri ve sürücü koltuğunu tak. Kabin parçaları ve farları da takabilirsin.
4. Kırmızı benzin, mavi antifriz ve sarı motor yağı bidonlarını sırayla getir. Doğru kapağa nişan alıp **R** ile doldur. Yakıt kapağı çekicinin sağında, arka kapının hemen gerisindedir. Motor yağı ve antifriz önden doldurulur. Kaputu taktıysan önce aç. Antifriz için radyatör, yağ için motor takılı olmalı. Kalan sıvı bidonla yere bırakılır.
5. **B** ile bin. **I** (noktasız büyük I) ile motoru çalıştır. **↑** ile 1. vitese geç, **W** ile gaz ver. **C** ile iç ve dış kamera arasında geç. İlk benzinlik, garajdan ileri gidince yolun solunda yaklaşık 420 metre sonra çıkar.
6. **Esc → Kaydet** ile ilerlemeni sakla. Otomatik kayıt yok. Çıkarken **Kaydet ve çık** da kullanılabilir.

## Dorse, yük ve bakım

- Garajdan ileri çıkınca yaklaşık **180 m** sonra sol bankette duran dorsenin biraz önüne geç. **C** ile dış kameraya geç, aynı yöne bakarak geri yanaş. Sol altta pim mesafesi **1,42 m** veya altına düşünce dur. Sürücü koltuğunda **R** ile bağla. Ayırmak için durup aynı tuşa bas.
- Yaya olarak dorseye yandan yaklaş. Elindeki parçayı platformun üzerine uzatıp **G** ile bırak. Sabitlendiğinde mesaj çıkar. **E** ile geri al. Eşyalar sürüşte sabitlenir. Yüklerin birbirine çarpması ve istif dengesi hesaplanmaz.
- **Zımpara** ilk garajda sol duvarın ön tarafındaki tezgahta ve yol duraklarında bulunur. Gövdeye veya paslı kapıya, kaputa, bagaj kapağına ya da motora bak. Sol fareyi basılı tut veya **E** ile tek tek sürt. Tam paslı yüzey üç geçişte temizlenir. Zımpara 120 etkili geçişten sonra yırtılır. Bu işlem motor sağlığını değiştirmez.
- Çekici **V12** ile başlar. İlk dört durakta sırasıyla **V4, V8, V12 ve V16** bulursun. Her motor her araç ailesine takılır. Büyük motor daha fazla çekiş sağlar ve daha çok yakıt tüketir. Kontağı kapatıp kaputu aç. Motora bakarak **F** ile sök. Yeni motora yer açmak için elindekini bırak.
- Sert darbeler çarpma yönüne ve hıza göre parçaları koparır. Düşen parçaları tekrar toplayıp takabilirsin. Tekerleklerde çekici ve otomobil ölçüleri farklıdır. Aynı modelin kapı ve camlarını kullan.
- Yeni başlangıç için boş bir kayıt yuvası seç. 0.1 kayıtları mevcut araçlarıyla açılır. Önceden ziyaret edilmiş duraklara yeni malzeme eklenmez. Aynı odadaki herkesin 0.2 kullanması gerekir.

## Kontroller

| Tuş | İşlev |
|---|---|
| W A S D | Yürü, sürüşte gaz / sol / fren / sağ |
| Sol Shift, Ctrl, Boşluk | Koş, eğil, zıpla |
| E | Al, tak, kapı veya kapak açıp kapat |
| Sol fare | Nesne al veya bırak. Menteşeyi sürüklerken basılı tut |
| Sağ fare + hareket, fare tekerleği | Eşyayı iki eksende döndür, taşıma mesafesini ayarla |
| Sol Shift + G | Nesneyi fırlat |
| R (çekicide) | Dururken dorseyi bağla veya ayır |
| F, G, R | Parça sök, eldeki eşyayı bırak, sıvı doldur |
| B, I, L | Bin veya in, kontak, farlar |
| ↑ ve ↓ | Vites artır veya azalt. Sıra R, N, 1, 2, 3, 4, 5 |
| Boşluk, T | El freni, durduğunda devrilmiş aracı düzelt |
| C, Tab | Araç kamerası, yaya servis rehberi |
| Esc | Oyun menüsü, kayıt ve ayarlar |

Manuel viteste debriyajı oyun yönetir. Geri gitmek için dur, ↓ ile boştan R'ye geç ve W'ye bas. Otomatik viteste durduktan sonra S ile geri git. **Esc → Ayarlar** içinden şanzımanı, grafik kalitesini, kamera hareketini ve tuşları değiştirebilirsin.

## Arkadaşlarla oynamak

- **Yerel ağ** menüsünden farklı oyuncu adları seçin. Oturumu açacak kişi oda adını, kapasiteyi ve isteğe bağlı şifreyi belirleyip **Yeni oda aç** seçeneğini kullanır. Sunucu sahibi de kapasiteye dahildir. Tüm yeni odalar sekiz koltuklu Bozkır 630 çekiciyle başlar.
- Diğer oyuncular **Oda ara** ile listeden bir oda seçebilir. Alternatif olarak sunucunun Esc menüsünde yazan yerel IPv4 adresi girilebilir. Gerekirse oda şifresini yazıp **Katıl** seçeneğini kullanın. Kişisel hesap şifrenizi kullanmayın.
- Aynı araca **B** ile binin. Boşta olan ilk takılı koltuğa oturursunuz. Sürücü koltuğu doluysa yolcu koltuğu gerekir. Başka otomobilleri yol boyunca bulabilirsiniz.
- **Yalnızca sunucu sahibi** ortak dünyayı kaydeder. Esc, ağdaki dünyayı durdurmaz. Sunucu kapanınca oda kapanır. Kayıtlar menüsünden aynı dünya yeniden açılabilir. Şifre diske yazılmaz, her açılışta yeniden seçilir. Aynı oyuncu adıyla katıldığında kayıtlı konum kullanılır. Ayrılan kişinin elindeki eşya yere bırakılır ve koltuğu boşalır.
- Yalnızca izinli ve güvenilir yerel ağlarda kullanın. Oda keşfi UDP, oyun TCP üzerinden 41738 numaralı bağlantı noktasını kullanır. Cihazlar arası trafiği engelleyen ağlarda tek oyunculu mod çalışmaya devam eder. İnternete açık bir sunucu hizmeti yoktur.

## Kayıt ve sorun giderme

Kayıtlar **%USERPROFILE%\Dustbound\worlds.sqlite**, ayarlar **%USERPROFILE%\Dustbound\settings.json** dosyasındadır. Başlatıcının Python ortamı **%LOCALAPPDATA%\Dustbound\py-env** içinde tutulur. USB belleğe yalnızca proje klasörünü kopyalamak kayıtları taşımaz. Oyun kapalıyken kendi kayıt klasörünü ayrıca yedekleyebilirsin.

- **Motor çalışmıyorsa** aküyü, benzini, motoru ve harareti kontrol et. Motor çalışıyor ama araç gitmiyorsa dört tekerleği ve vitesi kontrol et. Parça sökmek için önce kontağı kapat.
- **Kayıt açılamıyorsa** aynı yuvaya daha önce en az iki kez kayıt yapıldıysa önceki sürümü deneyebilirsin. Bu yedek, veritabanı dosyasının tamamının kaybına karşı koruma sağlamaz.
- **Oyun yavaşsa** Ayarlar'dan **Dinamik çözünürlük** ayarını açık tut ve düşük grafik profilini kullan. Düşük profilde gerçek zamanlı gölge haritası ve canlı aynalar kapanır. Orta profilde dinamik çözünürlük 3B görüntüyü en çok 720p çizer. Yazılar ekran çözünürlüğünde kalır. Pencere modunda çözünürlük değiştirilebilir.
- **Video dosyası yoksa** menü sabit bir çöl resmiyle açılır. Bilgisayarın Python veya uygulama çalıştırma izinleri kısıtlıysa okulun kurallarına uy.
- Bu sürümde asıl keşif alanı yol koridorudur. Yol bölümleri yeniden üretilir. Yol dışındaki uzak kaya ve dağlar dekor amaçlıdır. Yan yapılar dışarıdan keşfedilir. Çarpışma ve süspansiyon oyun için basitleştirilmiştir.

## Kaynaklar ve doğrulama

| Konum | İçerik |
|---|---|
| `main.py` | Ekranlar, ayarlar, tuşlar ve ana döngü |
| `game/layout.py`, `game/art.py`, `game/render.py` | Yerleşim, modeller, malzemeler, çevre ve kameralar |
| `game/sim.py`, `game/physics.py`, `game/interaction.py` | Araç davranışı, çarpışma ve nişan kontrolü |
| `game/carry.py`, `game/haul.py` | Taşıma, yük ve dorse bağlantısı |
| `game/lighting.py`, `game/vehicles.py`, `game/landscape.py`, `game/workshop.py` | Işık, pas, araç, çevre ve tamirhane |
| `tools/mannequin.py`, `assets/Mannequin.blend`, `assets/mannequin.json`, `game/actors.py` | Beyaz mankenin Blender kaynağı, oyunda kullanılan parçalar ve hareketleri |
| `game/network.py`, `game/storage.py` | Yerel ağ ve üç kayıt yuvası |
| `assets/Dustbound.blend` | Blender 4.5 ile üretilmiş düzenlenebilir model kopyası |
| `tools/blender_source.py` | Aynı geometriyi Blender'a aktaran araç |
| `preview` | Oyun motorundan alınan görüntüler |

Oyun doğrudan Python'daki geometriyi kullanır. Blender dosyası çalışma anında yüklenmez. .blend dosyasını değiştirirsen değişiklikler oyuna otomatik aktarılmaz. Mermer, pas ve ışık efektleri çalışma sırasında uygulanır.

Proje dizinindeki denemeler için oyunun Python ortamını kullan. **Baslat.cmd --test** gerçek bir gizli PyRay penceresinde geçici kayıtlarla menü, tuşlar, yükleme ve oda açmayı dener. Diğer testler aşağıdadır.

```powershell
python -m unittest discover -s tests -v
python -m tools.walkthrough
python -m tools.endurance
python -m tools.benchmark
python -m tools.scene_benchmark
python -m tools.gallery
```

Yürüme denemesi karakteri yön tuşlarına karşılık gelen komutlarla hareket ettirir. Uzun yol denemesi araç fiziğini görüntü çizmeden 100 km boyunca çalıştırır. Grafik denemesi 720p gizli pencerede kısa bir sürüşü ölçer. Bu ölçümler okul ağında yapılan bir denemenin yerini tutmaz.

Menü videosu [Mixkit’in çölde pikap çekiminden](https://mixkit.co/free-stock-video/pickup-truck-traveling-through-a-desert-in-an-aerial-shot-41534/) uyarlanmıştır. [Mixkit Stock Video Free License](https://mixkit.co/license/) kapsamındaki bu video menüde sessiz, yatay çevrilmiş ve yeniden boyutlandırılmış olarak oynatılır. Grafik paketi [raylib-python-cffi](https://github.com/electronstudio/raylib-python-cffi) üzerinden kullanılır. Değiştirilmemiş raylib, cffi ve pycparser dağıtımlarının kendi lisansları `wheels` içindeki paketlerde yer alır.