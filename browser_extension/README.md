# Meetlate tarayıcı eklentisi

İlk prototip, kısa bir WAV'ı WebRTC göndericisine takarak Google Meet'teki giden ses kanalını sınamak için hazırlandı. Kurulum, tarayıcıya bir Windows mikrofon aygıtı eklemez. Deneme, toplantıda seçili mikrofonun giden izini geçici olarak sentetik bir iz ile değiştirir. Bu aşama canlı çeviri bağlantısı ve gelen ses yakalama geliştirilmeden önce doğrulanacak.

## Kurulum ve yerel demo

1. Edge'de `edge://extensions`, Chrome'da `chrome://extensions` sayfasını aç.
2. **Geliştirici modu** seçeneğini aç ve **Paketlenmemiş öğe yükle** ile bu `browser_extension` klasörünü seç. Manifest V3 ve tarayıcının yerleşik API'leri kullanılıyor. Derleme adımı veya bağımlılık kurulumu gerekmiyor.
3. Meetlate simgesinden **Yerel WebRTC demosu** bağlantısını aç ve **Demoyu başlat** düğmesine bas. İstersen kendi WAV dosyanı seç. Varsayılan kısa bir ton kullanır. Ses yerel WebRTC alıcısından gelir. **Sesi kes** ile durdurup demoyu yeniden başlatabilirsin.

## İki katılımcıyla Google Meet WAV denemesi

1. Katılımcıların onay verdiği bir test görüşmesi aç. Eklenti yüklenmeden önce açılmış Meet sekmesini yenile. Toplantıya mikrofon açıkken katıl.
2. Meet sekmesi odaktayken eklenti simgesine tıkla ve **Meet WAV denemesini aç** düğmesine bas. Panelde en fazla 15 saniye ve 2 MB boyutunda, konuşma içeren bir RIFF WAV seç.
3. **WAV’ı toplantıya gönder** düğmesine bas. Karşı katılımcı WAV'ı duyduğunu ve fiziksel mikrofona konuştuğunda bu sırada konuşmayı duymadığını doğrulasın. Video açıkken görüntünün devam ettiğini kontrol et.
4. Ayrı denemelerde **Sesi kes**, Meet'in mikrofon kapatma düğmesi ve WAV'ın doğal bitişini kontrol et. WAV bittiğinde veya panelden durdurulduğunda denenen iz sessiz kalır. **Toplantı mikrofonuna dön** düğmesi, aynı mikrofon ve gönderici hâlâ geçerliyse mikrofonu geri bağlar.
5. Bağlantı değişirse panel sayfayı yenilemeyi isteyebilir. Cihaz değişimi ve yeniden katılma için önce WAV'ı durdur. Bu durumların platform davranışını test kaydına ayrıca ekle.

Panel, aktif bir çağrıda tarayıcının aygıt ve grup kimliği bildirdiği tek bir WebRTC mikrofon göndericisi arar. Aday yoksa veya birden fazlaysa ses yönlendirmesine başlamaz. Testin kabul ölçütü, gerçek katılımcının aldığı sestir. Tarayıcı sürümünü ve varsa gönderici değişimi, mute ve yeniden katılma sorunlarını kaydet.

## Doğrulama durumu

| Ortam | Sonuç |
| --- | --- |
| Edge 159.0.4402.55, yüklü eklentinin yerel demo sayfası | WebRTC alıcısında WAV sinyali ölçüldü. Durdurma, kaynak temizliği, yeniden başlatma ve doğal bitiş geçti. |
| Edge 159.0.4402.55, yerel toplantı benzetimi ve sahte mikrofon | Eklenti paneli açıldı. Gerçek WebRTC göndericisinde iz değişimi, sessiz durdurma, fiziksel giriş izini açık eylemle geri bağlama ve mute geçti. |
| Gerçek iki katılımcılı Google Meet, Chrome, Zoom Web, Teams Web ve Discord Web | Platform uyumluluğu henüz doğrulanmadı. |

Repo kökünden gönderici yaşam döngüsü testleri:

```powershell
node --test browser_extension/tests/meet-hook.test.cjs
```

Gerçek Google Meet WAV testi tamamlandıktan sonra aynı backend oturumunda iki bağımsız PCM/WebSocket akışı eklenebilir. Giden WAV toplantı izine, gelen WAV ise kulaklığa yönlendirilir. Repo rehberine göre gelen ses için önce uzak WebRTC izi denenir. Sekme yakalama gerekirse gelen çeviri sesi yakalanan kaynağın dışında oynatılır.
