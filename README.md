# Dustbound 0.9.1 · Çöl Yolculuğu

Beyaz mermerli tamirhanede dorsesiz Bozkır 630 çekicini topla, depoyu doldur ve çöl yoluna çık. Tek başına ya da internet veya yerel ağ üzerinden toplam 2–8 kişi oynayabilirsin.

## Taşınabilir Windows paketi

[**Dustbound-0.9.1.exe**](https://github.com/anomalydevv/Beyond-The-Road/releases/download/v0.9.1/Dustbound-0.9.1.exe) dosyasını aç. İlk çalıştırmada oyun ve kendi Python ortamı kullanıcı klasörüne otomatik çıkarılır. ZIP sürümünde [**Dustbound-0.9.1-Okul-Windows.zip**](https://github.com/anomalydevv/Beyond-The-Road/releases/download/v0.9.1/Dustbound-0.9.1-Okul-Windows.zip) arşivini tamamen çıkarıp **Baslat.cmd** dosyasını aç. 64 bit Windows 10/11, OpenGL 3.3 ve kullanıcı klasörüne yazma izni gerekir. Python ve oyun kitaplıkları `runtime` içinde gelir. Oyun çevrimdışı çalışır. Yeni sürümleri almak için internet gerekir. Düşük donanımda 960 × 540 ve düşük grafik düzeyini seç.

[Deneme görüntülerini indir](https://github.com/anomalydevv/Beyond-The-Road/releases/download/v0.6.0/Dustbound-0.6.0-Galeri.zip). Bu arşiv isteğe bağlıdır. Çıkartmalar oyun paketinde bulunur.

**İnternet odası** için **Çok oyunculu → Bağlantı** düğmesine İnternet görünene kadar bas. Farklı oyuncu adları kullanın. Oda adını, kapasiteyi ve istersen bir oda şifresi belirleyip **Yeni oda aç** seç. Arkadaşların aynı oda adını ve şifreyi girip **Katıl** seçsin. IP girmeye gerek yok. Oyun sunucusuna TCP 41739 üzerinden bağlanılır. Odayı açan kişi ayrılabilir. En az bir kişi içerideyken aynı adla dönebilirsin. İnternet odasında kalıcı kayıt yoktur. Son kişi ayrıldığında veya sunucu yeniden başladığında dünya silinir.

**Yerel ağ** için **Çok oyunculu** ekranında herkes farklı bir ad ve aynı oyun paketini kullansın. **Bağlantı** düğmesiyle doğrudan IP, ortak klasör veya oda listesi seçilir. Odayı açan kişi kapasiteyi seçip **Yeni oda aç** der. Okulda mevcut bir yazılabilir paylaşım varsa aşağıdaki ortak klasör adımlarını izleyin.

- **M** yalnızca yerel ağda oda sahibinde çalışır. Önce taşınacak oyuncuyu, sonra hedefi seç. Hedef olarak kendini veya başka birini seçebilirsin. Eldeki eşya geride kalır. Araç taşınmaz.
- Garajdan çıkınca sağdaki **MARKET** tezgâhına git. **E** ile aç, elin boşken fotoğrafı seç. **Her dünyada ilk çıkartma bir kez ücretsizdir.** Bu hakkı tüm oyuncular paylaşır. Yeniden katılınca veya kayıt açılınca hak yenilenmez. Hediye satılamaz. Sonrasında Mahmut, İsmail, Baran, Spor, Ekip, İbo ve İbo 2 çıkartmaları 60 TL. Damalı bayrak ve şimşek 45 TL, sökücü 15 TL.
- Durmuş bir arabanın takılı kaputuna veya kapısının ortasına bak. Önizleme sadece sana görünür. **E** ile uygula veya **G** ile bırak. Her panel ayrı fotoğraf tutar. Yeni fotoğraf o paneldekini değiştirir. Fotoğraf sökülen parçayla taşınır. Damalı bayrak ve şimşek fotoğraf bulunmayan kapılarda görünür. Sprey gövdeyi boyar.
- **K → Mahmut • Poyraz V12** yalnızca tek oyuncuda rastgele renkli, çıkartmalı arabayı oluşturur. Normal alışveriş her oyuncuya açık.
- Eşya taşırken aynı yöne hızla dön. Güç göstergesi sarıya döndüğünde **G** ile bırak. Eşya dönüş yönüne doğru savrulur. Durduğunda güç azalır. **Shift + G** düz fırlatmayı sürdürür.

## Otomatik güncelleme

0.4.0 ve daha eski paketlerde güncelleyici yok. İlk geçişte yukarıdaki Windows paketini yeni bir klasöre çıkarıp **Baslat.cmd** dosyasını aç. Eski kayıtların aynı kullanıcı klasöründe kalır.

- Windows'ta her açılışta [GitHub sürümleri](https://github.com/anomalydevv/Beyond-The-Road/releases) kontrol edilir. Yalnızca daha yeni kararlı sürümün Windows paketi indirilir. Geliştirme dalındaki değişiklikler ve ön sürümler kurulmaz.
- Yeni bir paket varsa videolu Raylib penceresinde indirme miktarı, hız ve kurulum aşaması görünür. **Esc** ile bu kez kullandığın sürümü açabilirsin. Hata durumunda **Enter** yeniden dener. İnternet yoksa oyun kurulu sürümle devam eder.
- Güncelleyici dosya boyutunu ve yayında belirtilen SHA-256 değerini karşılaştırır. Bu değer, paketin indirme sırasında değişip değişmediğini kontrol eder. Yeni kopya `%LOCALAPPDATA%\Dustbound\versions` altında ayrı bir klasöre kurulur. Ana menü çizildiğinde güncelleme etkinleşir. Sonraki açılışlarda aynı EXE dosyasını veya **Baslat.cmd** dosyasını kullan. GitHub sorgu sınırına ulaşılırsa oyun sürüm bilgisini doğrudan yayın ekinden alır. İndirme kesilirse bir kez otomatik yeniden dener.
- Yalnızca klasördeki kopyayı başlatmak ve ağ kontrolünü atlamak için `Baslat.cmd --offline` veya `python main.py --offline` kullanılabilir. Test menüsü sadece tek oyuncuda **K** veya **Esc → Test menüsü** ile açılır. Yerel ağda oda sahibi dahil herkes için kapalıdır. Tek oyuncuda dolu depolu araç ekleyebilir, elin boşken sprey veya çıkartma alabilirsin. Araca bakıp **E** ile uygula. **K** veya **Esc** menüyü kapatır.

## Araç renkleri ve kazalar

[R4 ve gölgesi](preview/r4-golge.png) · [Takla ve kopan parçalar](preview/takla.png) · [Motosikletten düşüş](preview/savrulma.png)

- Yeni araçlar ve dorseler 16 renkten biriyle gelir. Renk kayıtta korunur. Eski araçların boyası değişmez. Kopan kapı ve kaput da rengini taşır.
- Araçlar çarpışınca kütle, darbe noktası ve birbirlerine göre hızları savrulmayı belirler. Sert darbelerde araç yan yatabilir, birkaç takla atabilir veya tekerleklerinin üzerine düşebilir. Dorse bağlıyken çekici bağlantıyı korur.
- Motosiklet devrilirse sürücü düşer. Sert çarpışmalarda kabindeki yolcular da savrulabilir. Motosiklette ve çatı koltuğunda daha düşük bir darbe yeterlidir. Karakter düşüş yönüne doğru kollarını uzatır ve dizlerini toplar. Darbe ve yere iniş can götürür. Hayatta kalırsan yavaşladıktan sonra kendiliğinden kalkarsın.
- Kazada kamera dışarı geçer. Araç durduktan sonra içindeyken veya yanına yürüyerek **T** ile düzelt. Kopan parçaları toplayıp **E** ile yeniden tak.
- Karakterin [gidonu](preview/omuz.png), [tüfeği](preview/tutus.png) ve [kapı kolunu](preview/kavrama.png) tutarken omuzdan ele kadar nasıl büküldüğünü yakın çekimlerde görebilirsin.

## Yelkovan R4 ve uzun yol

[İlk benzinlik](preview/ilk_durak.png) · [Ön kaldırma](preview/tek_teker.png) · [Viraj](preview/viraj.png) · [Şalter bağlantısı](preview/kablo.png) · [Sürücü paneli](preview/salter.png)

- Tek oyuncuda **K → Motosiklet • Yelkovan R4** ile dolu depolu motosiklet çağır. Yeni dünyada yaklaşık 420. metredeki ilk benzinlikte, pompaların arasında da bir R4 var. Ön tekerleği ve aküsü hemen yanında. Parçayı eline al, yuvaya bak ve **E** ile tak.
- **B** ile bin, **I** ile çalıştır. Manuel viteste **↑** ile birinci vitese geç. **W** ile hızlan. Küçük düzeltmeler için **A** veya **D** tuşuna dokun. Basılı tuttukça motosiklet hızına bağlı olarak yaklaşık 30 dereceye kadar yatar.
- Düz giderken gazla birlikte **Sol Ctrl** tuşunu basılı tut. Ön teker yavaşça yükselir. Tuşu bırakınca iner, **S** ile frenleyince daha hızlı iner. **C** kamerayı değiştirir.
- Yeni rotalarda yapıların yaklaşık %60’ı kaldırıldı. Bazı durakların arası 2,65 km. Eski kayıtlarda daha önce keşfettiğin son durağa kadar yapılar korunur. İlk benzinliği önceden ziyaret ettiysen ilerideki duraklarda R4 arayabilirsin.

## Evler, yol araçları ve bidonlar

- Evlerin zemin katına ortadaki açık girişten gir. Pencereler saydamdır ve geçişi engeller. Yiyecek ve yedek parçalar için odaların içine de bak.
- Yeni keşfedilen duraklardaki otomobillerde 8–10 parça eksiktir. Sonraki duraklarda bulabileceğin R4’ün üç parçası eksiktir. Araca uyan parçaları çevrede ve evlerde ara. **K** menüsünden çağrılan araçlar tam gelir.
- Boşalan bidon elinde kalır. **K → Boş bidon** ile de alabilirsin. Dolu bidonu eline alıp yerdeki boş bidona bak veya boş bidonu tutup dolu olana bak. **R** veya **E** tuşunu basılı tut, istediğin litrede bırak. Aynı türden iki dolu bidon arasında eldeki bidondan hedefe akar.
- Bidon elindeyken fare tekerleği her adımda **0,1 L**, **Shift** ile **1 L** değiştirir. Sıfırda serbest doluma dönersin. Örneğin 2,5 L seçip **R** tuşunu basılı tutarsan mevcut miktarın üzerine en fazla 2,5 L eklenir. Daha erken bırakabilir veya akış sırasında **Shift** ile saniyede 0,2 litreye yavaşlatabilirsin. Kap boşaldığında, hedef dolduğunda veya hedefi kaybettiğinde akış kesilir.
- Kontağı kapatıp boş bidonla aracın yakıt, yağ veya antifriz girişine bak. **R** ile araçtan al. Dolu bidonla aynı işlemi yaparak araca geri koyabilirsin. Benzin ve motorin karışmaz.

## Dizel motor ve yol olayları

- Dizel V8 motoru tamirhane, depo veya hurdalıkta bulabilirsin. İstasyonlarda benzin ve motorin bulunur. **K** menüsünden de motor, motorin veya yağ alabilirsin. Kontağı kapat, kaputu aç, eski motoru sök ve dizeli tak. Yakıt türü değişince depodaki yakıt ayrı bir bidona aktarılır.
- Motorin ve yağı ayrı ayrı doldur. Yağ girişine bakıp **R** ile akışı başlat, 4 L civarında tekrar **R** ile durdur. Oyunda dizel motor 5 L yağla çalışırsa ambele başlar. Duman ve geri sayım görünür.
- **Yalnızca oyun içinde** 7 saniye dolmadan **W + Boşluk** tuşlarını birlikte 3 saniye basılı tut. Boşluk el frenidir. Bırakırsan süreyi baştan doldurman gerekir. Başarı halinde motor durur. Süre biterse veya pompaya hızla çarparsan parçalar dağılır. Parçaları toplayıp tekrar tak, kaputu en sona bırak.
- İlk çelik köprü yaklaşık 640 metrede. Yol boyunca çöl, çam vadisi ve karlı geçitler arasında ilerlersin. Sirok GT’nin yanında güçlü bir muhafız bekler.

## Sürüş ve hava durumu

- **Tab** ile mini haritayı aç veya kapat. Kuzey üstte kalır. Yeşil ok yönünü, turuncu kareler diğer araçları, mavi noktalar arkadaşlarını gösterir. Haritada garajı, durakları ve çekiciye bağlı olmayan dorseleri görebilirsin. Araçtayken 540 m, yayayken 270 m çevren görünür.
- **P** yaya durumunda servis listesini ve parça etiketlerini, araçta motor bilgilerini ve tuşları gösterir. Normal sürüşte hız, vites, yakıt, sıcaklık ve kilometre sağ altta kalır.
- **J** ile geniş dikiz görüntüsünü aç. Geri viteste görüntü otomatik açılır. Çizgiler düz zeminde aracın veya bağlı dorsenin genişliğini gösterir. Dorse takılıysa kamera arka kapının ötesine geçer. Boşa veya ileri vitese döndüğünde önceki ayna seçimin geri gelir.
- Her koltuktan **Boşluk** ile el frenini çekebilirsin. Herkes tuşu bırakınca fren çözülür. Gazı, direksiyonu ve vitesi sürücü yönetir.
- Bulutlar yaklaşırken görüş azalır. Yağmur başladığında ön cam silecekleri otomatik çalışır. Fırtınada yıldırım, yan rüzgâr ve daha yoğun yağış görülür. Asfalt kuruyana kadar fren mesafesi artar. Kayıt açıldığında ve arkadaşların katıldığında aynı hava devam eder.
- İlk iki duraktan sonra benzinlik, hurdalık ve depo dışındaki duraklarda **Sirok GT** çıkma olasılığı %4, **Poyraz V12** çıkma olasılığı %1. İkisinin de yanında bir muhafız var.
- **Poyraz V12** yedi ileri vitesli. Motoru sökmek veya yağ koymak için arka camlı kapağı aç. Ön kapağın altında küçük bir bagaj, akü ve radyatör var. **K → Roketli Poyraz V12** seçeneğiyle gelen iki roketi araçtayken **Q** ile birlikte ateşleyebilirsin. Roketler tek kullanımlık.
- Yol boyunca kütük dağ evleri, teraslı villalar ve çiftlik evleri de çıkabilir. Evlerin çevresinde yiyecek, klinikte ilk yardım çantası, tamirhanede bakım sıvısı ara. Önceden ziyaret ettiğin duraklarda malzemeler yeniden oluşmaz.

## Dorse, market ve şalter

- **B** ile inmeden önce dur. Kapın kapalıysa ilk basışta açılır. Açılınca tekrar **B** ile koltuğunun yanından in. Sökük kapıdan doğrudan inebilirsin.
- Kapalı dorsenin arka yanından **L** ile rampayı aç ve rampanın alt ucundan yukarı yürü. İçeride **G** ile eşya bırakabilirsin. Rampa üzerinde oyuncu varken kapatma ve içeride biri varken araç yükleme engellenir.
- Başlangıç garajında, ilk benzinlikte (yaklaşık 420 m) ve mola tesisinde tezgâha yaklaşıp **E** ile alım satım yap. Her oyuncu 0 TL ile başlar. Satın alınan ürün eline gelir. **G** ile bırakıp yeni bir ürün alabilirsin. Normal zombiler 5 TL, koşucular 10 TL, muhafızlar ve kabile reisleri 20 TL bırakır. Paranın üzerinden geçerek topla. Araçla toplarsan sürücünün hesabına geçer.
- **V** yüzeye hizalamayı açıp kapatır. Aracın, dorsenin, duvarın veya zeminin yüzeyine bak. Hizalama basitleştirilmiş çarpışma kutularını kullanır. Sağ fare basılıyken yatay ve dikey hareketle döndür. **Z** ile kaynak yap. Serbest modda havada da sabitleyebilirsin.
- Şalter elindeyken durmuş aracın ön paneline veya sürücü kapısına bakıp **E** ile tak. Kapıyı açman gerekmez. Serbest bir noktaya sabitlemek için **Z** kullan. Şalteri sökmek için elin boşken üzerine bakıp **Z** tuşuna bas.
- Cihazı **Z** ile sabitle. **X** ile İngiliz anahtarını çıkar. **E** ile önce kapalı şalteri, sonra cihazı seç. Kesik sarı çizgi hedefi, mavi çizgi bağlı cihazı, yeşil çizgi çalışan cihazı gösterir. Kırmızı kesik çizgiyi gördüğünde **E** ile bağlantıyı sökebilirsin. En fazla 30 metre uzaktaki cihazları bağlayabilirsin.
- **X** ile anahtarı kaldır. Dışarıdan **E**, sürüşte **Q** ile aç ve kapat. Ön panelde bağlı bir şalter varsa öncelik ondadır. Gösterge açık veya kapalı olduğunu ve bağlı cihaz sayısını gösterir.
- Projektör ışık verir. Jet motoru bağlı aracı veya dorsenin çekicisini iter. Silahlar mermi bitene kadar ateş eder. Roket tek kullanımlıktır. Silah ve roketler zombileri etkiler. Boş elle **Z** ile kaynak sökülünce bağlantı da ayrılır.

## Çatı koltuğu, kabileler ve hava olayları

1. Araç dururken bir koltuk al. Yedek için **K → Koltuk** seçeneğini de kullanabilirsin. Aracın yanından çatının ortasındaki çerçeveyi hedefle. Yeşile dönünce **E** ile döner koltuğu tak. Araç başına bir çatı koltuğu takılır. Sökmek için kontağı kapat, koltuğu boşalt ve **F** tuşuna bas.
2. Silahı eline al, koltuğa bak ve **B** ile bin. Arkadaşın zaten oturuyorsa araç dururken onun gövdesine nişan alıp **E** ile silahı ve kalan mermileri ver. Alıcının eli boş olmalı. Silahı ilk benzinlikte bulabilir, marketten satın alabilir veya tek oyuncuda **K → Tüfek** ile deneyebilirsin.
3. Sürücü aracı yönetirken yolcu **sol tık** ile ateş eder. Tarayıcıda basılı tut. Çatı koltuğu her yöne döner. Hassas nişan için **C** ile göz hizasına geç. Durunca **G** ile silahı aracın yanına bırakabilir veya **B** ile silahla inebilirsin.
4. Yeni keşfedilen hurdalıklarda ve yıkık evlerde kırmızı sancakları ara. İlk kabile üçüncü durakta, başlangıçtan yaklaşık 1,6 km ileride. Çalışan motor ve silah sesi kabileyi uzaktan uyarır. Koşucular iki yandan yaklaşır, reis daha dayanıklıdır. Yavaşlarsan araca zarar verebilirler. Kampı temizleyince ateş çukurunun yanında silah, konserve ve sağlık kiti bulursun.
5. Yoldayken şiddetli fırtınada hortum oluşabilir. **Tab** haritasındaki çizgi hortumun gidiş yönünü gösterir. Rotasından çık, açık kapıları kapat. Rüzgâr aracı yana iter, savunmasız oyunculara zarar verir ve araç başına en fazla üç dış parçayı koparır. Parçaları sonradan toplayabilirsin. Başlangıç garajının içi korunaklıdır. Denemek için açık alanda **K → Hortum başlat** seç. Çölde kum fırtınası da görüşü azaltır.

Yerel ağda odadaki herkes bu paketi kullanmalı. Eski sürümlerin ağ bağlantısı uyumsuzdur. Daha önce keşfedilen duraklar yeniden oluşturulmaz.

## Zombiler ve silahlar

Garajdan yol boyunca 850 metreyi geçince zombiler %8 daha hızlı koşar ve yakın dövüşte 2 puan daha fazla hasar verir.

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

1. SERVİS yazan kapıya bakıp sol tıkla. Fareyle etrafına bak. **P** ile parça etiketlerini ve servis listesini açıp kapat.
2. Zemindeki parçaları, tezgâhları, yan odalardaki sandıkları kontrol et. Garajın iki büyük kanadını da ayrı ayrı sol tıklayarak aç. Tekerlekler ve bazı kapılar dışarıda olabilir. Bütün parçalar mevcut, konumları her yeni oyunda değişir.
3. Parçaya bak, **E** ile al ve ortadaki paslı gövdenin yanına götür. Parçaya uygun mavi çerçevenin ortasına bak. Yeşil olduğunda **E** ile tak. Turuncu çerçevede ekrandaki uyarıyı izle. Sol ön yuvaya bir koltuk takarak sürücü yerini hazırla. Motoru, aküyü, radyatörü, dört tekeri ve sürücü koltuğunu tak. Kabin parçaları ve farları da takabilirsin.
4. Bidonlara bakarak ekrandaki sıvı türünü ve litre miktarını kontrol et. Doğru kapağa nişan alıp **R** tuşunu basılı tut. Yakıt kapağı çekicinin sağında, arka kapının hemen gerisindedir. Motor yağı ve antifriz önden doldurulur. Kaputu taktıysan önce aç. Antifriz için radyatör, yağ için motor takılı olmalı. Tuşu bırakınca veya hedefi kaybedince akış durur. Kalan sıvı bidonda kalır.
5. **B** ile bin. **I** (noktasız büyük I) ile motoru çalıştır. **↑** ile 1. vitese geç, **W** ile gaz ver. **C** ile iç ve dış kamera arasında geç. İlk benzinlik, garajdan ileri gidince yolun solunda yaklaşık 420 metre sonra çıkar.
6. **Esc → Kaydet** ile ilerlemeni sakla. Otomatik kayıt yok. Çıkarken **Kaydet ve çık** da kullanılabilir.

## Oyunda manuel sürüş

- **P** sürüş rehberini açar. Manuel viteste eğim ve devre göre ekranda kısa öneriler çıkar.
- Yokuşta durduğunda **U** ile park frenini çek. Birinci viteste **W** ile gaz ver. Devir yükselince gazı koruyup **U** ile freni bırak. Yüksek viteste araç güç kaybediyorsa **↓** ile vites küçült.
- Manuel viteste **Sol Shift** basılıyken motorun gücü tekerleklere gitmez. Bıraktığında yeniden kavrar. Debriyaj kullanmadan da vites değiştirebilirsin.
- İnişte gazı kesip viteste kal. Düşük viteste motor freni daha güçlüdür. Boş viteste veya debriyaj basılıyken bu etki kaybolur.

## Bagaj ve eşya taşıma

Takılı tekerlekler birlikte döner ve ön tekerlekler direksiyonu izler. **F** ile söktüğün tekerleği sağ fareyle döndürebilir, **Shift + sağ fare** ile yana yatırabilirsin. Dik konumda ileri fırlatırsan zeminde yuvarlanır. **E** ile yuvasına taktığında tekrar araca bağlanır.

- **E** ile eşyayı al. Tekerlekle mesafeyi, sağ fare basılıyken tekerlekle yüksekliği ayarla. Sağ fareyi basılı tutup fareyi hareket ettirerek eşyayı döndür.
- Bagajı **E** ile aç. Tırda kabinin hemen arkasındaki küçük kutuya yandan yaklaş. Eşyayla içine bakıp **G** ile yerleştir. Bagaj kapalıyken içindekileri almak için önce kapağı aç, sonra eşyaya bakıp **E** tuşuna bas.
- Kamyonetin kasasına, ön kaputa ve yatay arka kapaklara da **G** ile eşya bırakabilirsin. Kapak üzerindeki eşyayı almadan kapağı açamazsın. Sığmayan eşya elinde kalır.

## Dorse, yük ve bakım

- Garajdan ileri çıkınca yaklaşık **180 m** sonra sol bankette duran dorsenin biraz önüne geç. **C** ile dış kameraya geç, aynı yöne bakarak geri yanaş. Ekranın altında pim mesafesi **1,42 m** veya altına düşünce dur. Sürücü koltuğunda **R** ile bağla. Ayırmak için durup aynı tuşa bas.
- Yaya olarak dorseye yandan yaklaş. Elindeki parçayı platformun üzerine uzatıp **G** ile bırak. Sabitlendiğinde mesaj çıkar. **E** ile geri al. Eşyalar sürüşte sabitlenir. Yüklerin birbirine çarpması ve istif dengesi hesaplanmaz.
- **Zımpara** ilk garajda sol duvarın ön tarafındaki tezgahta ve yol duraklarında bulunur. Gövdeye veya paslı kapıya, kaputa, bagaj kapağına ya da motora bak. Sol fareyi basılı tut veya **E** ile tek tek sürt. Tam paslı yüzey üç geçişte temizlenir. Zımpara 120 etkili geçişten sonra yırtılır. Bu işlem motor sağlığını değiştirmez.
- Çekici **8 ileri vitesli**. Yeni oyunda başlangıç garajındaki motor %78 sağlığa sahip bir V4. Çekiciye uygun V8 bulduğunda daha iyi çekiş elde edersin. Yedek motorlar tamirhane, hurdalık ve depolarda çıkabilir. V12 ve V16 nadirdir. Motoru sökmek için kontağı kapat, motor kapağını aç ve motora bakıp **F** tuşuna bas.
- Sert darbeler çarpma yönüne ve hıza göre parçaları koparır. Düşen parçaları tekrar toplayıp takabilirsin. Tekerleklerde çekici ve otomobil ölçüleri farklıdır. Aynı modelin kapı ve camlarını kullan.
- Yeni başlangıç için boş bir kayıt yuvası seç. 0.1 kayıtları mevcut araçlarıyla açılır. Önceden ziyaret edilmiş duraklara yeni malzeme eklenmez. Aynı odadaki herkesin 0.9.1 kullanması gerekir.

## Hayatta kalma ve taşıma

- **Z** ile elindeki parçayı bulunduğu yere sabitle. Araç veya dorse yakınındaysa parça onunla hareket eder. Boş elle parçaya bakıp **Z** ile sök.
- Kapalı dorsenin arkasında 6 m boşluk bırak. Yandayken **L** ile rampayı aç. Yolcular insin. Aracı rampayla hizala ve birinci viteste **W** ile içeri sür. Arka tampon da içeri girince **Boşluk** ile dur. **Y** aracı park ettiğin yerde sabitler ve seni rampanın yanına indirir. **L** ile rampayı kapat.
- İndirmek için çekiciyi durdur. Yaya olarak arkadan **L** ile rampayı aç, **Y** ile bağları çöz ve sürücü koltuğuna geç. **I** ile motoru çalıştır. İleri girdiysen geri viteste rampadan in. Otomatik viteste **S**, düz viteste boştan **↓** ve ardından **W** kullan.
- **Boşluk** el frenidir. Hızlı giderken direksiyonla birlikte kısa süre kullanarak yanlayabilirsin. Yüksek devirde gazı kesince egzoz patlar. Nadir nitro tüpünü araç yanında E ile tak, gaz verirken N ile kullan. Hararet artınca nitro kesilir.
- Klinik, yıkık ev ve terk edilmiş bina dahil dokuz durak türü var. Konserve veya sağlık kitini alıp **E** ile kullan. Tabanca, tüfek ve tarayıcı sol tıkla ateş eder. Tarayıcı için basılı tut. Silahların mermisi sınırlıdır. İlk benzinlikte tabanca bulunur.
- Can sıfırlanınca, ağır kazada veya yüksekten düşünce **1** son araç, **2** en yakın hayattaki arkadaş, **3** başlangıç evi. Mini haritadaki toplam mesafe yürüyüşü ve araç yolculuğunu kapsar.

## Kontroller

| Tuş | İşlev |
|---|---|
| W A S D | Yürü, sürüşte gaz / sol / fren / sağ |
| Sol Shift, Ctrl, Boşluk | Koş, eğil, zıpla. Ctrl ile açık veya sökülmüş kapıdan yürüyerek gir. Kabinde oturmadan hareket edebilirsin |
| E | Al, tak, kaput veya bagaj kapağını açıp kapat |
| Sol fare | Nesne al veya bırak. Kapıya sol tıklayarak aç veya kapat. Elle hareket ettirmek için basılı tut. Sola veya aşağı sürükleyerek aç, sağa veya yukarı sürükleyerek kapat |
| Sağ fare + hareket, fare tekerleği | Eşyayı döndür, taşıma mesafesini ayarla |
| Shift + sağ fare + yatay hareket | Eşyayı yana yatır |
| Sol Shift + G | Nesneyi fırlat |
| R (çekicide) | Dururken dorseyi bağla veya ayır |
| F, G, R | Parça sök, eldeki eşyayı bırak, basılı tutarak sıvı aktar |
| B, I, H | Bin veya in, kontak, farlar |
| O | Kabin lambasını aç veya kapat. Sürücü ve içeride oturan yolcular kullanabilir. Lamba farlardan bağımsız çalışır ve kayıtla korunur. |
| ↑ ve ↓ | Vites artır veya azalt. Sıra R, N, 1–5. Sirok GT 1–6, Poyraz V12 1–7, çekici 1–8 |
| U | Ön koltuktan park frenini çek veya bırak. Vitesin yanındaki kola sol tıklayarak da kullanabilirsin |
| Sol Shift (manuel) | Basılı tutarak debriyajı ayır, bırakarak kavrat |
| Boşluk, T | Her koltuktan el freni, durduğunda devrilmiş aracı düzelt |
| C, J | Araç kamerasını değiştir, geniş dikiz görüntüsünü aç veya kapat |
| Tab, P | Mini harita, servis ve sürüş rehberi |
| L, Y | Rampayı aç/kapat, aracı sabitle veya bağlarını çöz |
| Esc | Oyun menüsü, kayıt ve ayarlar |

Manuel viteste debriyajı oyun yönetir. Geri gitmek için dur, ↓ ile boştan R'ye geç ve W'ye bas. Otomatik viteste durduktan sonra S ile geri git. **Esc → Ayarlar** içinden şanzımanı, grafik kalitesini, kamera hareketini ve tuşları değiştirebilirsin.

## Arkadaşlarla oynamak

**Çok oyunculu → Kayıttan oda aç** ile kayıtlı dünyanı seç. Oyuncu adını girip **Odayı aç** düğmesine bas. Dolu bir ağ yuvası eski dünyayı yeniden açar. Eski sürümde otomatik bir ad kullandıysan ad girişinin altındaki önceki adını aynen yaz. Arkadaşların güncel oyunla ve kayıtlı adlarıyla yeniden katılabilir.

**Kayıtlar → Ağda aç** ile tek oyunculu kaydı boş bir yuvaya kopyala. Oda kapasitesini ve istersen şifreyi seçip **Odayı aç** düğmesine bas. İlk kayıt korunur.

- **Çok oyunculu** menüsünden farklı oyuncu adları seçin. Oda açmak veya katılmak için ad zorunludur. İlk girişte yazdığın adı oyun hatırlar. Oturumu açacak kişi oda adını, kapasiteyi ve isteğe bağlı şifreyi belirleyip **Yeni oda aç** seçeneğini kullanır. Sunucu sahibi de kapasiteye dahildir. Tüm yeni odalar sekiz koltuklu Bozkır 630 çekiciyle başlar.
- **Doğrudan IP** seçeneğinde sunucunun Esc menüsündeki yerel adresi girin. **Oda listesi** modunda iki taraf da bu modu seçtikten sonra **Oda ara** ile odayı bulabilirsiniz. Gerekirse oda şifresini yazıp **Katıl** seçeneğini kullanın. Kişisel hesap şifrenizi kullanmayın.
- **Ortak klasör** modunda oyun bir ağ bağlantı noktası açmaz. Herkesin zaten okuma, yazma ve oluşturduğu dosyaları kaldırma iznine sahip olduğu güvenilir bir ağ klasörü gerekir. **Bağlantı → Ortak klasör → Klasör** alanına yolu **Ctrl + V** ile yapıştırın. Her iki tarafta aynı paylaşımı ve oda adını seçin. Biriniz odayı açtıktan sonra diğerleri **Katıl** seçeneğini kullanabilir. Oda sahibi ağ kaydını açarken de bu yöntemi seçebilir.
- Bu mod geçici oyun verilerini paylaşımda tutar. Klasöre erişimi olanlar bu verileri okuyabilir. Yalnızca oyun grubunuzun erişebildiği bir paylaşım kullanın. Yavaş bir paylaşımda gecikme artabilir. Oyun beklenmedik şekilde kapanıp oda adı kullanımda kalırsa yeni bir oda adı seçin. Kalıcı kayıt oda sahibinin bilgisayarındadır.
- Aynı araca **B** ile binin. Boşta olan ilk takılı koltuğa oturursunuz. Sürücü koltuğu doluysa yolcu koltuğu gerekir. Başka otomobilleri yol boyunca bulabilirsiniz.
- **Yalnızca sunucu sahibi** ortak dünyayı **Esc → Kaydet** ile kaydeder. Esc, ağdaki dünyayı durdurmaz. Sunucu kapanınca oda kapanır. Kayıtlar menüsünden aynı dünya yeniden açılabilir. Şifre kayda yazılmaz. Misafirler **aynı oyuncu adıyla** dönünce konum, bakış yönü, eldeki eşya, silah ve mermiler, can, açlık, para ve koltuk korunur. Koltuk söküldüyse veya dolduysa oyuncu aracın yakınına iner. Parçalar, kaynaklı cihazlar, sıvılar, boya, çıkartmalar ve toplanmamış paralar ortak dünyada saklanır. Eski sürümlerin kaydetmediği misafir bilgileri geriye dönük yüklenemez.
- Yalnızca izinli ve güvenilir yerel ağlarda kullanın. Oda keşfi UDP, oyun TCP üzerinden 41738 numaralı bağlantı noktasını kullanır. Cihazlar arası trafiği engelleyen ağlarda tek oyunculu mod çalışmaya devam eder.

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
| `game/sim.py`, `game/physics.py`, `game/dynamics.py`, `game/interaction.py` | Araç davranışı, çarpışma, takla ve nişan kontrolü |
| `game/actors.py`, `game/falls.py`, `game/ragdoll.py` | Karakterin yumuşak eklemleri, araçtan savrulma, korunma ve ayağa kalkma |
| `game/carry.py`, `game/haul.py` | Taşıma, yük ve dorse bağlantısı |
| `game/lighting.py`, `game/vehicles.py`, `game/landscape.py`, `game/workshop.py` | Işık, pas, araç, çevre ve tamirhane |
| `tools/mannequin.py`, `assets/Mannequin.blend`, `assets/mannequin.json`, `game/actors.py` | Beyaz karakterin Blender kaynağı ve oyun parçaları. Blender zaman çizelgesinde 1. kare referans pozu, 16 yürüyüş, 76 oturma, 101 kavrama, 126 uzanma |
| `game/weather.py` | Kayda ve yerel ağdaki ortak oyun saatine bağlı hava durumu |
| `tools/sport.py`, `assets/SirokGT.blend`, `assets/sport.json`, `game/sport.py` | Spor arabanın Blender kaynağı, oyuna aktarılan parçalar ve geometri yükleyicisi |
| `game/network.py`, `game/storage.py` | Yerel ağ ve sayfalı kayıt yuvaları |
| `tools/motorbike.py`, `assets/YelkovanR4.blend`, `assets/bike.json` | Motosikletin düzenlenebilir Blender kaynağı ve oyundaki parçaları. Yeniden oluşturmak için `blender --background --factory-startup --python tools/motorbike.py` |
| `tools/poyraz.py`, `assets/PoyrazV12.blend`, `assets/poyraz.json` | Poyraz için `blender --background --factory-startup --python tools/sport.py -- poyraz` |
| `assets/Dustbound.blend` | Blender 4.5 ile üretilmiş düzenlenebilir model kopyası |
| `tools/blender_source.py` | Aynı geometriyi Blender'a aktaran araç |
| `tools/expedition.py`, `assets/Expedition.blend`, `assets/expedition.json` | Döner koltuk, sancak, barikat ve ateş çukuru. Blender ile yeniden üretmek için `blender --background --factory-startup --python tools/expedition.py` |
| `game/disasters.py`, `tools/effects.py` | Hortum fiziği ve ses efektleri. Rüzgâr, aktarım ve ateş seslerini `python -m tools.effects` ile yeniden üretebilirsin. |
| `preview` | Oyun motorundan alınan görüntüler |

Okul paketinde oyun için gereken model verileri bulunur. Düzenlenebilir Blender dosyaları kaynak klasöründedir. Blender 4.5 kuruluysa `blender --background --factory-startup --python tools/sport.py` komutu hem `SirokGT.blend` hem de `sport.json` dosyasını yeniden üretir. Blender'da elle yaptığın değişiklikleri ayrı adla sakla. Oyun Blender dosyasını doğrudan okumaz.

### Yeni sürüm hazırlama

Windows'ta 64 bit Python 3.14 ile `game/version.py` sürümünü artır. `python -m tools.dev --paket` ve ardından PowerShell'de `.\tools\oneclick.ps1` çalıştır. `.dustbound-dev` içindeki doğrulanmış ZIP, EXE ve `Dustbound-update.json` dosyalarını aynı kodun `vX.Y.Z` etiketli kararlı GitHub sürümüne birlikte ekle. Yayından sonra `python -m tools.update_check --live` ile kurulumu ve ana menüyü doğrula.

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
