# Meetlate tarayıcı eklentisi

Meetlate, Google Meet'te konuştuğun dili yerel backend'de çevirir ve karşı tarafa çevrilmiş sesi gönderir. WebRTC göndericisi, çeviri açıkken fiziksel mikrofon yerine üretilen sesi taşır. Şu anki canlı akış giden ses için çalışır. Karşı tarafın sesini çevirecek gelen akış sonraki kapsamdır.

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
2. Dil yönünü seç ve **Çeviriyi başlat** düğmesine bas. Panelin çevirinin açık olduğunu bildirmesini bekle. Bağlantı hazırlanırken Meet mikrofonu normal çalışır.
3. Bir cümle söyle ve kısa bir ara ver. Örneğin Türkçe → İngilizce yönünde “Merhaba, bugün toplantımıza başlıyoruz.” de. Karşı katılımcı, sesli İngilizce çeviriyi duyduğunu ve orijinal cümleyi duymadığını doğrulasın.
4. **Çeviriyi durdur** düğmesine basınca giden ses kesilir. Fiziksel mikrofonu yeniden kullanmak için **Toplantı mikrofonuna dön** düğmesine bas. Meet'te mikrofon kapalıysa bu durum korunur.
5. Ayrı bir turda çeviri sırasında Meet'te mikrofonu kapat, cihaz değiştir veya görüşmeye yeniden katıl. Çeviri kesildiğinde panelden **Toplantı mikrofonuna dön** ve aynı sekmede çeviriyi tekrar başlat.

Sağ üstteki okla paneli küçültebilirsin. Küçük panelde çeviri durumu ve dil yönü görünür. Çeviri çalışıyorsa **Durdur** düğmesi de kullanılabilir.

Konuşma dökümü varsayılan olarak kapalıdır. Katılımcıları bilgilendirdikten sonra, çeviriyi başlatmadan önce **Konuşma dökümünü yerel olarak kaydet** seçeneğini işaretleyebilirsin. Bu seçim orijinal ve çevrilmiş metni yerel veritabanına kaydeder. Çeviri durduğunda seçim sıfırlanır. Eklenti açtığı oturumlarda rapor üretimini kapalı tutar.

Eklenti, dil yönü ve kayıt tercihi eşleşen bir aktif oturuma bağlanabilir. Durdurma, eklentinin açtığı yerel oturumu kapatır. Haricen açılan bir oturumda yalnızca eklentinin WebSocket akışı durur.

## Ses ve bağlantı

Meet sekmesi, kullanıcının görebildiği panelden açıkça başlatıldığında mevcut mikrofon izini bir AudioWorklet üzerinden okur. Filtreli örnekleme, mono 16 kHz PCM16 little-endian üretir. Her WebSocket ikili mesajı, sessizlik dahil, 1024 byte'tır. Eklentinin service worker'ı yalnızca yerel REST ve WebSocket iletişimini yürütür. Sekmedeki çeviri sesi sadece giden WebRTC izine bağlanır.

Worker, backend'in JSON ve WAV mesajlarını sırayla doğrular. Çeviri parçaları FIFO oynatılır. Bağlantı kesilince, mute durumunda veya gönderim kuyruğu dolunca sentetik ses kesilir. **Durdur** hemen sesi keser, backend'e `stop` gönderir ve akışın kapanmasını en fazla 10 saniye bekler. Prototip yerel kullanım içindir. Dağıtım öncesi backend oturum yetkilendirmesi ve Origin doğrulaması ekipçe tamamlanmalı.

## Doğrulama

```powershell
node --test browser_extension/tests/meet-hook.test.cjs browser_extension/tests/live-stream.test.mjs browser_extension/tests/background.test.mjs
```

- İki katılımcı önceki WAV prototipini gerçek Google Meet'te doğruladı.
- Edge 159.0.4402.55 üzerinde yüklü eklentiyle, sahte mikrofon ve yerel test backend'i kullanılarak PCM gönderimi, WAV alımı ve WebRTC oynatma sınandı. Giden seste test WAV'ının frekansı ölçüldü. Durdurma, mute, mikrofona dönüş ve bağlantı hatasında sesi kesme kontrolleri geçti.
- Kullanıcı gerçek Meet görüşmesinde canlı giden çevirinin çalıştığını bildirdi. Eklenti simgesindeki **Yerel ses demosu** bağımsız WAV testi olarak kullanılabilir.
