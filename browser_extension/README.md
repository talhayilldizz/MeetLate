# Meetlate tarayıcı eklentisi

Meetlate, Google Meet görüşmesinde mikrofonunu karşı tarafın diline, sekmedeki konuşmayı da senin diline çevirir. Çeviri yerel backend'de çalışır.

## Kurulum

1. [Ana README'deki backend kurulumunu](../README.md#geliştirme-ortamını-kurma-windows) tamamla. Backend `http://127.0.0.1:8000/api/models/status` adresinde `ready` dönmeli.
2. Chrome'da `chrome://extensions`, Edge'de `edge://extensions` sayfasında geliştirici modunu aç. Bu `browser_extension` klasörünü **Paketlenmemiş öğe yükle** ile seç. Eklenti kuruluysa kartındaki **Yeniden yükle** düğmesini kullan.
3. Açık Meet sekmesini yenile ve Meetlate simgesinden **Meet panelini aç** düğmesine bas. Eklentinin bu sekmenin sesini yakalayabilmesi için paneli tarayıcıdaki Meetlate simgesinden aç.

## İki katılımcıyla canlı test

1. Katılımcıları bilgilendir. Windows'ta kullanacağın hoparlörü veya kulaklığı varsayılan ses çıkışı olarak seç. Meet'e mikrofon açıkken katıl.
2. [Meetlate web arayüzündeki Overview sayfasında](http://127.0.0.1:5173/#/) dil yönünü ve konuşma dökümü tercihini seçip **Start meeting** düğmesine bas. Ardından Meet panelinde **Çeviriyi başlat** düğmesine bas.
3. **İki yönlü çeviri açık** yazısını bekle. Türkçe konuş ve kısa bir ara ver. Karşı katılımcı İngilizce çeviriyi duymalı. Ardından o İngilizce konuşsun. Sen Türkçe çeviriyi duymalısın. İki yönde de çeviri açıkken orijinal konuşmanın duyulmadığını doğrula.
   Birden fazla cümle içeren konuşmayı da dene. İlk çevrilmiş cümlenin sesinin sonuç tamamlanmadan başlayabildiğini, diğer cümlelerin sırayla ve üst üste binmeden oynadığını doğrula.
4. **Çeviriyi durdur** ile iki hattı kapat. Meet'in orijinal sesi geri gelir. Fiziksel mikrofonu geri bağlamak için aynı düğmede beliren **Toplantı mikrofonuna dön** seçeneğini kullan. Tekrar başlatırsan eklenti aynı aktif oturuma bağlanır. Oturumu kapatmak için web arayüzünde **End meeting** düğmesine bas.
5. Testi hem hoparlörle hem kulaklıkla tekrarla. Çeviri durduğunda veya sekme kapandığında ses yakalama sona ermeli. Çevrilmiş ses yeni bir çeviri olarak tekrar duyulmamalı.

Gelen ses izni alınamazsa Meet sekmesindeyken tarayıcıdaki Meetlate simgesinden paneli tekrar aç. Aktif oturum yoksa eklenti web arayüzünden toplantı başlatmanı ister. Giden hat birden fazla olası mikrofon izi bulursa güvenli biçimde durur.

## Ses ve oturum

- Giden WAV, Meet'in mikrofon göndericisine takılan sentetik WebRTC izine gider. Başlatma sırasında eski mikrofon bağlantısı ancak iki yön hazır olduğunda değiştirilir.
- Gelen hat, kullanıcının başlattığı Meet sekmesinin yalnızca sesini `tabCapture` ile alır. Chrome sekmenin orijinal yerel sesini keser. Eklentinin ayrı ses sayfası yalnızca Türkçe çeviriyi varsayılan ses çıkışına verir; bu ses yakalanan Meet sekmesine geri bağlanmaz. Ters dil yönünde yerel oynatma buna göre İngilizce olur.
- İki hat `/api/sessions/active` ile bulunan oturumun ayrı WebSocket'lerini ve mevcut 16 kHz mono PCM16 sözleşmesini kullanır. Kayıt etkinleştirildiğinde yalnızca orijinal ve çevrilmiş metin yerel veritabanına yazılır. Web arayüzü oturumun yaşam döngüsünü, eklenti ses bağlantılarını yönetir.
- Early TTS açıksa her yönde oynatılan ses dahil en fazla altı WAV oynatıcıda, on WAV da worker'ın bekleme kuyruğunda tutulur. Eski protokolde üç WAV oynatıcıda, beş WAV beklemede tutulmaya devam eder. Her WAV en fazla 4 MiB olabilir. Oynatıcı, sıradaki WAV'ı önceden çözebilir ve bir ses bitmeden sonraki sesi başlatmaz. Kapasite dolarsa yeni gelen parça atlanır ve panel yön başına atlanan ses parçası sayısını gösterir. Oturum açık kalır.

## WebSocket protokolü

Eklenti her iki yön için `ws://127.0.0.1:8000/api/streaming/{session_id}/{direction}?early_tts=1` adresini kullanır. Yeni backend `stream_ready.early_tts: true` ile Early TTS'yi bildirir. Bu alanı göndermeyen eski backend'ler de desteklenir. PCM gönderim biçimi `16.000 Hz`, mono, signed PCM16 LE ve 1.024 baytlık karelerdir.

| Backend olayı | Eklentinin davranışı |
|---|---|
| `translation_audio_chunk` | `session_id`, `direction`, `segment_id` (boş olmayan metin), 1'den başlayan ardışık `chunk_index`, `audio_size` ve `audio_format: "wav"` doğrulanır. Hemen sonraki binary WAV'ın boyutu ve başlığı kontrol edilir, ilgili yönün FIFO oynatma kuyruğuna iletilir. |
| `translation_completed` | Çeviri, ölçüm ve varsa `transcript_id` dahil sonuç metadata'sı alınır. Early TTS'de `segment_id` ve `audio_count` ile segment tamamlanır. Eski protokolde `audio_size` ve `audio_format` varsa takip eden WAV oynatılır. Ses alanları yoksa binary mesaj beklenmez. |
| `translation_failed` | `segment_id`, `audio_count` ve `partial_audio` varsa segment sonucu doğrulanır. Kısmen çevrilen segmentin alınmış geçerli parçaları FIFO'da bir kez oynatılır, panel kısmi hatayı bildirir ve sonraki segmente geçilir. |
| `stream_end`, bağlantının kapanması veya yerel durdurma | Ses yakalama ve oynatma durur, bekleyen WAV'lar temizlenir. Yeni bağlantı eski kuyruğu devam ettirmez. |

Her yönde segmentler FIFO sırasında gelir. Bir segmentin parçaları tekrar gönderilirse, arada parça eksikse veya JSON ile ilişkili binary WAV arasına başka mesaj girerse eklenti bağlantıyı kapatır. Early TTS parçalarından sonra aynı segment için bir bütün WAV gelmesi de protokol hatasıdır. `stop` ile backend'de drain işlemi sürerken eklenti yeni ses oynatmaz.

## Doğrulama

```powershell
node --test browser_extension/tests/*.test.*
```

0.3.x sürümlerinde giden çeviri gerçek Meet görüşmesinde çalıştı. Gelen WebRTC izi yaklaşımı yerel laboratuvar testlerinde çalıştı, gerçek Meet'te ise bazı oturumlarda sessiz PCM üretti. 0.4.0'ın sekme sesi yaklaşımını gerçek Meet'te iki kişiyle doğrulamak için yukarıdaki adımları kullan.

Early TTS için Node testleri iki yönün protokolünü, WAV eşleştirmesini, FIFO sırasını, kuyruk taşmasını, kısmi hatayı ve bağlantı kapanışını simüle eder. Gerçek Chrome/Edge ve iki katılımcılı Meet görüşmesiyle ilk sesin gecikmesi ve cümleler arasındaki ses geçişleri ayrıca doğrulanmalıdır.
