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
4. **Çeviriyi durdur** ile iki hattı kapat. Meet'in orijinal sesi geri gelir. Fiziksel mikrofonu geri bağlamak için aynı düğmede beliren **Toplantı mikrofonuna dön** seçeneğini kullan. Tekrar başlatırsan eklenti aynı aktif oturuma bağlanır. Oturumu kapatmak için web arayüzünde **End meeting** düğmesine bas.
5. Testi hem hoparlörle hem kulaklıkla tekrarla. Çeviri durduğunda veya sekme kapandığında ses yakalama sona ermeli. Çevrilmiş ses yeni bir çeviri olarak tekrar duyulmamalı.

Gelen ses izni alınamazsa Meet sekmesindeyken tarayıcıdaki Meetlate simgesinden paneli tekrar aç. Aktif oturum yoksa eklenti web arayüzünden toplantı başlatmanı ister. Giden hat birden fazla olası mikrofon izi bulursa güvenli biçimde durur.

## Ses ve oturum

- Giden WAV, Meet'in mikrofon göndericisine takılan sentetik WebRTC izine gider. Başlatma sırasında eski mikrofon bağlantısı ancak iki yön hazır olduğunda değiştirilir.
- Gelen hat, kullanıcının başlattığı Meet sekmesinin yalnızca sesini `tabCapture` ile alır. Chrome sekmenin orijinal yerel sesini keser. Eklentinin ayrı ses sayfası yalnızca Türkçe çeviriyi varsayılan ses çıkışına verir; bu ses yakalanan Meet sekmesine geri bağlanmaz. Ters dil yönünde yerel oynatma buna göre İngilizce olur.
- İki hat `/api/sessions/active` ile bulunan oturumun ayrı WebSocket'lerini ve mevcut 16 kHz mono PCM16 sözleşmesini kullanır. Kayıt etkinleştirildiğinde yalnızca orijinal ve çevrilmiş metin yerel veritabanına yazılır. Web arayüzü oturumun yaşam döngüsünü, eklenti ses bağlantılarını yönetir.
- Her yönde oynatıcıda en fazla üç ses ve bekleme sırasında beş ses tutulur. Oynatıcıda yer açılınca en eski bekleyen ses sıraya girer. Sekiz parça birden doluysa sonraki parça atlanır ve panel bunu gösterir. Oturum açık kalır.

## Doğrulama

```powershell
node --test browser_extension/tests/*.test.*
```

0.3.x sürümlerinde giden çeviri gerçek Meet görüşmesinde çalıştı. Gelen WebRTC izi yaklaşımı yerel laboratuvar testlerinde çalıştı, gerçek Meet'te ise bazı oturumlarda sessiz PCM üretti. 0.4.0'ın sekme sesi yaklaşımını gerçek Meet'te iki kişiyle doğrulamak için yukarıdaki adımları kullan.
