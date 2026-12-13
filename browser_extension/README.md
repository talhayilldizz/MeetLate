# Meetlate tarayıcı eklentisi

Meetlate, Google Meet'te giden konuşmayı toplantıya, gelen konuşmanın çevirisini kendi kulaklığına yönlendirir. Gelen ses özelliği, Meet'in uzak WebRTC ses izlerini kullanan ilk prototiptir.

## Kurulum

1. [Ana README'deki backend kurulumunu](../README.md#geliştirme-ortamını-kurma-windows) tamamla. Yerel backend'e `127.0.0.1:8000` üzerinden erişilebilmeli ve modeller hazır olmalı.
2. Edge'de `edge://extensions`, Chrome'da `chrome://extensions` sayfasını aç. **Geliştirici modu** ile bu `browser_extension` klasörünü **Paketlenmemiş öğe yükle** seçeneğinden yükle. Önceki sürüm kuruluysa eklentinin **Yenile** düğmesini kullan.
3. Eklenti yüklenmeden veya güncellenmeden önce açık olan Meet sekmesini bir kez yenile. Sonraki durdurma, cihaz değişimi ve tekrar başlatma işlemleri aynı sekmede yapılabilir.

Açık renkli eski paneli görüyorsan eklenti kartında güncel sürümün göründüğünü kontrol et. Eklenti bir ZIP arşivinden çıkarılmış eski bir klasöre bağlıysa güncel bu `browser_extension` klasörünü yükle ve eski kopyayı devre dışı bırak. Ardından Meet sekmesini yenileyip yeşil Meetlate simgesinden paneli aç.

Repo kökünden model durumunu kontrol et:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/models/status
```

`status` alanı `ready` olmalı. Panelde `configuration.source_language` ve `configuration.target_language` alanlarındaki yönü seç. Backend mevcut sözleşmede yalnızca hazırladığı dil yönüyle oturum açar.

## İki katılımcıyla canlı test

1. Katılımcılara çeviriden bahset ve test görüşmesine mikrofon açıkken katıl. Meetlate simgesinden **Meet panelini aç** düğmesine bas.
2. **Benim dilim → karşı tarafın dili** alanını örneğin **Türkçe → İngilizce** olarak ayarla ve **Giden çeviriyi başlat** düğmesine bas. Panelin çevirinin açık olduğunu bildirmesini bekle. Bağlantı hazırlanırken Meet mikrofonu normal çalışır.
3. Bir cümle söyle ve kısa bir ara ver. Örneğin Türkçe → İngilizce yönünde “Merhaba, bugün toplantımıza başlıyoruz.” de. Karşı katılımcı, sesli İngilizce çeviriyi duyduğunu ve orijinal cümleyi duymadığını doğrulasın.
4. **Giden çeviriyi durdur** düğmesine basınca giden ses kesilir. Fiziksel mikrofonu yeniden kullanmak için **Toplantı mikrofonuna dön** düğmesine bas. Meet'te mikrofon kapalıysa bu durum korunur.
5. Ayrı bir turda çeviri sırasında Meet'te mikrofonu kapat, cihaz değiştir veya görüşmeye yeniden katıl. Çeviri kesildiğinde panelden **Toplantı mikrofonuna dön** ve aynı sekmede çeviriyi tekrar başlat.

## İki katılımcıyla gelen sesi test et

1. **Benim dilim → karşı tarafın dili** alanında **Türkçe → İngilizce** seç. Gelen akış bu ayarı ters yönde kullanır, yani **İngilizce → Türkçe**.
2. Kulaklığını bilgisayarında varsayılan ses çıkışı olarak seç. Katılımcıyı bilgilendir ve karşı taraf katıldıktan sonra **Gelen çeviriyi başlat** düğmesine bas.
3. Karşı taraf “Hello, the meeting starts now” gibi kısa bir İngilizce cümle söylesin ve beklesin. Önce Meet'in normal sesi, ardından Meetlate'in Türkçe çevirisi kulağında duyulmalı. Karşı taraf, Türkçe çevirinin toplantıya geri gitmediğini doğrulasın.
4. Karşı taraf sessizken aynı cümlenin tekrar tekrar çevrilmediğini kontrol et. **Gelen çeviriyi durdur** düğmesi yerel çeviri sesini keser. Sonra giden çeviriyi açıp aynı görüşmede gelen çeviriyi yeniden başlatarak her yönü ayrı ayrı durdurmayı dene.

Panel **uzak WebRTC ses izi bulunamadı** derse karşı tarafın aynı görüşmede bağlı olup olmadığını kontrol et. İngilizce sesi duyduğun hâlde panel bu mesajı veriyorsa tarayıcı sürümünü ve mesajı kaydet. Bu adım, Meet'in alıcı izlerini bu yöntemle bulmanın mümkün olup olmadığını gösterir.

### Gelen ses duyuluyor, Türkçe çeviri duyulmuyor

Türkçe çeviriyi duyması gereken kişinin bilgisayarında **Türkçe → İngilizce** dil ayarıyla **Gelen çeviriyi başlat**'a bas. İngilizce konuşan kişi birkaç saniye konuşurken **Gelen ses tanılaması** bölümünü aç. Bu bölüm AudioWorklet'ten alınan kareleri, WebSocket'e verilen kareleri ve PCM seviyesini gösterir. Ham ses dosyası veya konuşma içeriği kaydetmez. Döküm istenmiyorsa konuşma dökümü seçeneğini kapalı bırak.

- **PCM toplamı artmıyorsa** AudioWorklet çıkışı panelde görünmüyordur. Uzak iz sayısına ve paneldeki bağlantı mesajına bak.
- **PCM toplamı artıyor ve konuşma boyunca oturum tepe seviyesi `−∞ dBFS` ya da tabana yakın kalıyorsa** karelerde konuşmaya karşılık gelen bir sinyal görünmüyordur. Etkin ve toplam iz sayılarını da paylaş.
- **Son ölçümde PCM seviyesi var ve WebSocket sayacı artıyorsa** **Algılanan konuşma** ile **Backend’in son olayı** satırlarına bak. Böylece backend'in konuşmayı algılayıp algılamadığı ayrılır.
- **WAV alınıyor ama oynatılan sayaç artmıyorsa** WAV çözme veya yerel oynatma mesajını kontrol et. Oynatılan sayaç artıyorsa varsayılan ses çıkışının kulaklık olduğunu doğrula.

Son ölçüm yaklaşık bir saniyeyi, oturum tepesi başlatıldığından beri en yüksek örneği gösterir. WebSocket sayısı eklentinin bağlantıya teslim ettiği karelerdir. Backend'in işlemesini konuşma ve WAV sayaçlarından takip et.

Sürüm **0.3.2** iz başına **Meet oynatıcısı eşleşmesi**, **RTP paket/seviye** ve **Web Audio girişi** bilgisi gösterir. Eşleşme, oynayan ve sesi açık bir sayfa öğesinin aynı WebRTC izini kullandığı anlamına gelir. Meet sesi başka bir şekilde oynatıyorsa eşleşme görünmeyebilir. RTP paket sayısı artarken Web Audio girişi ve PCM sıfırsa sinyalin tarayıcıdaki ses hattına ulaşmadığı görülür. RTP seviye alanı bazı oynatma biçimlerinde sıfır gösterebilir. PCM ile Web Audio girişini birlikte değerlendir.

Chromium, bir uzak izde Web Audio'ya sıfır örnek verebiliyor. Eşleşen oynatıcı ve okunabilir ses yoksa eklenti kısa bir beklemeden sonra aynı iz için sessiz bir yardımcı oynatıcı açar. Eşleşme oluştuğunda veya gelen çeviri durduğunda yardımcı oynatıcı kapanır. [Chromium hata kaydı](https://issues.chromium.org/issues/40094084)

Sağ üstteki okla paneli küçültebilirsin. Küçük panelde etkin yönler görünür. **Durdur** düğmesi açık akışları kapatır.

Konuşma dökümü varsayılan olarak kapalıdır. Katılımcıları bilgilendirdikten sonra, çeviriyi başlatmadan önce **Konuşma dökümünü yerel olarak kaydet** seçeneğini işaretleyebilirsin. Bu seçim orijinal ve çevrilmiş metni yerel veritabanına kaydeder. Çeviri durduğunda seçim sıfırlanır. Eklenti açtığı oturumlarda rapor üretimini kapalı tutar.

Eklenti, dil yönü ve kayıt tercihi eşleşen bir aktif oturuma bağlanabilir. İki WebSocket aynı oturum kimliğini kullanır. Eklentinin açtığı yerel oturum son yön durduğunda kapanır. Haricen açılan oturumlarda eklenti kendi WebSocket bağlantılarını kapatır.

## Ses ve bağlantı

Panelden başlatılan giden akış mikrofon izini, gelen akış ise bağlı uzak WebRTC alıcılarının ses izlerini kendi AudioWorklet düğümünde okur. Filtreli örnekleme, mono 16 kHz PCM16 little-endian üretir. Her WebSocket ikili mesajı, sessizlik dahil, 1024 byte'tır. Eklentinin service worker'ı yerel REST ve WebSocket iletişimini yürütür. Giden çeviri WAV'ı toplantının sentetik giden izine, gelen çeviri WAV'ı tarayıcının yerel ses çıkışına bağlanır. Gelen ses yakalama doğrudan uzak izleri okur.

Worker, backend'in JSON ve WAV mesajlarını sırayla doğrular. Çeviri parçaları FIFO oynatılır. Bağlantı kesilince, mute durumunda veya gönderim kuyruğu dolunca sentetik ses kesilir. **Durdur** hemen sesi keser, backend'e `stop` gönderir ve akışın kapanmasını en fazla 10 saniye bekler. Prototip yerel kullanım içindir. Dağıtım öncesi backend oturum yetkilendirmesi ve Origin doğrulaması ekipçe tamamlanmalı.

## Doğrulama

```powershell
node --test browser_extension/tests/meet-hook.test.cjs browser_extension/tests/live-stream.test.mjs browser_extension/tests/background.test.mjs browser_extension/tests/remote-inputs.test.cjs
```

- İki katılımcı önceki WAV prototipini gerçek Google Meet'te doğruladı.
- Edge 159.0.4402.55 üzerinde yüklü eklentiyle, sahte mikrofon ve yerel test backend'i kullanılarak PCM gönderimi, WAV alımı ve WebRTC oynatma sınandı. Giden seste test WAV'ının frekansı ölçüldü. Durdurma, mute, mikrofona dönüş ve bağlantı hatasında sesi kesme kontrolleri geçti.
- Kullanıcı gerçek Meet görüşmesinde canlı giden çevirinin çalıştığını bildirdi. Gelen akış Edge 159.0.4402.55 üzerinde iki yerel WebRTC ucu ve test backend'iyle sınandı. Farklı test frekanslarıyla yerel oynatma, döngü oluşmaması ve gelen hattı durdururken giden hattın akmaya devam etmesi doğrulandı. İzinli iki katılımcıyla gerçek Meet gelen ses testi sonraki adım.
- Gerçek Meet testinde 0.3.1, 278 PCM karesi gönderdi ve oturum tepesi sıfır kaldı. Edge 159.0.4402.55 ile yerel WebRTC testinde oynatıcı olmadan aynı belirti tekrarlandı. 0.3.2'de yardımcı oynatıcıyla ses PCM'e ulaştı. Ayrı testte görünür oynatıcıyla aynı iz eşleştirildi. 0.3.2'nin gerçek Meet doğrulaması bekleniyor.
