# AGENTS.md — Meetlate

Bu dosya repo genelinde insan geliştiriciler ve Codex/AI kodlama ajanları için bağlayıcı çalışma rehberidir. Daha alt dizindeki AGENTS.md varsa onun kapsam kurallarını da oku. Bu rehberdeki yol veya sözleşme güncel kaynakla uyuşmazsa önce kaynak kodu incele, farkı bildir; sessizce mimariyi değiştirme.

## 1. Proje ve hedef

Meetlate, Windows odaklı lokal AI toplantı çevirisi projesidir. AI inference ve isteğe bağlı kayıtlar yerelde kalır. TR↔EN ilk kapsamdır. React ve Vite arayüzü tarayıcıda çalışır. Ekip kararı: toplantı entegrasyonu tarayıcı eklentisiyle yapılacak; VB-CABLE, özel kernel driver, native uygulama injection veya platform botu ekleme. Chrome/Edge web toplantısı desteği hedef; native Zoom/Teams/Discord istemcileri henüz kapsamda değil. AI backend'i web servisine/buluta taşıma.

Talha backend ve Audio Bridge'i koordine eder. Furkan `browser_extension/` geliştirmesinden sorumlu. Önce küçük bir PoC ile gerçek toplantıda ses değişimini kanıtla, sonra kapsamı genişlet. Google Meet ilk PoC için öneridir, doğrulanmış uyumluluk değildir.

## 2. İşe başlamadan önce

1. `README.md`, bu dosya, `docker-compose.yml`, `backend/src/core/config.py`, ilgili router/schema ve testleri oku.
2. `git status` ile çalışma ağacını kontrol et; mevcut kullanıcı değişikliklerini geri alma. Kaynak dosyaları okumadan hayali fonksiyon/endpoint yazma.
3. Küçük, bağımsız değişiklikler planla. Talep dışı refactor, katman ekleme ve toplu yeniden yazma yapma. Çalışan prototipi koru.
4. Sözleşme veya bağımlılık değişecekse gerekçeyi, etkisini ve test planını açıkla. Backend API değişikliklerini Talha ile koordine et.
5. Testleri gerçekten çalıştırdıysan sonuçlarını bildir; çalıştırmadıysan açıkça söyle. Git push, destructive migration, gerçek oturum sonlandırma veya üretim ayarı değişikliği için yetki varsayma.

## 3. Mimari sınırlar

- `backend/src/models/`: SQLAlchemy ORM; `schemas/`: Pydantic giriş/çıkış sözleşmesi.
- `routers/`: ince HTTP/WS yönlendirmesi; `controllers/`: oturum, ayar, veri ve istek organizasyonu. Yeni `services/` katmanı açma.
- `engines/`: Whisper, Qwen, Piper, Silero model çağrıları. STT/TTS CPU, Qwen Ollama MVP yapılandırması korunur. Model seçim ekranı ve GPU optimizasyonu görev dışı.
- `pipelines/`: HTTP/WS'den bağımsız speech-to-speech aşamaları, StreamingPipeline ve FIFO StreamingQueue. İşlevleri controller'a taşıma.
- `audio/speech_buffer.py`: VAD frame/segment mantığı. `runtime/`: model preloading ve aktif bağlantı kayıtları.
- `streaming/`: AudioReceiver (PCM ve event), ResultHandler (metadata ve transcript), StreamProtocol (JSON + WAV gönderimi), StreamSession (task yaşam döngüsü). `StreamingController` doğrular ve StreamSession başlatır. Aynı gönderim kilidini koru; JSON ve ona ait WAV arasına başka mesaj girmesin.
- `TranscriptController.save_translated_transcript()`: dosya ve canlı çeviri için ortak kayıt noktası. Aktiflik/izin kontrolü ve transaction korunur. `require_active=True` dosya akışında 409 davranışı; varsayılan False streaming'de kayıt yok. `BEGIN IMMEDIATE` öncesi açık transaction olmamalı; inference sırasında DB transaction tutma. Manuel transcript endpoint'inin 404/409/403 davranışını koru.
- `audio_bridge/`: Windows host Python istemcisi; Docker dışında çalışır. Dinamik cihaz ve format seçimi, resampling ve oynatma. Eklentinin zorunlu bağımlılığı değildir; regresyon ve demo aracı olarak koru. ID'leri sabitleme.
- `browser_extension/`: Furkan'ın yeni, bağımsız bileşeni. Yerel WS/REST istemcisi; AI inference veya DB yazımı içermez. Eklenti kaynakları ve build bağımlılıkları kendi klasöründe. Gerekirse TypeScript, Vite/esbuild gibi küçük araç seti; seçim ve komutlar kendi README'sine yazılsın.
- `frontend/`: React ve Vite tabanlı yerel web arayüzü. Oturum, dil, kayıt ve transkript işlemleri mevcut backend API’si üzerinden yürütülür. Toplantı sesi tarayıcı eklentisinin sorumluluğundadır.
- Rapor/agent/RAG planlanan bileşenlerdir. Canlı çeviri yoluna agent ekleme.

## 4. Çalışan API sözleşmesi

Base URL: `http://127.0.0.1:8000`. Swagger `/docs`. `GET /api/models/status` -> ready. `POST /api/sessions/start` JSON: title, source_language, target_language, save_transcript, generate_report. Aynı anda tek aktif oturum; 409'u otomatik başka oturumu kapatarak çözme. `GET /api/sessions/active`, `POST /api/sessions/{id}/stop`. Oturum ID'si dinamik.

WS `ws://127.0.0.1:8000/api/streaming/{id}/{direction}`; yön `outgoing` source→target, `incoming` target→source. Aynı id, iki bağımsız bağlantı, yön başına tek istemci. `stream_ready` bekle; sample_rate=16000, channels=1, frame_bytes=1024. PCM signed 16-bit LE, 512 örnek, 32 ms. Binary frame, WAV/Opus/base64 değil. Sessizlik frame'lerini de gönder; VAD backend'de. İstemcide buffer/anti-alias resampling ve akış fazı korunmalı; frame uzunluğu her seferinde tam 1024.

JSON olayları: speech_start, speech_end, speech_discarded, translation_completed, translation_failed, queue_full, error, stream_end. `translation_completed` JSON + varsa hemen sonra binary WAV (`audio_size`, `audio_format`). Binary boyutu doğrula; WAV örnekleme frekansını header/decoder'dan al. Metadata zamanları stream ve session ayrımını korur; transcript_id null olabilir. FIFO sırası korunmalı; sınırsız kuyruk üretme, taşmayı ölç ve görünür kıl. WS text `stop` -> flush/drain -> stream_end/client_stopped. REST stop -> meeting_ended, iş iptali mümkün. WS kapanış kodları: 1000 normal, 1008 geçersiz/yinelenen/inaktif, 1013 model hazır değil, 1011 sunucu hatası. Aktif inference iptalinin native thread'i anında durdurduğu varsayılmasın.

## 5. Tarayıcı eklentisi kuralları

- MV3; minimum izin, yalnızca kullanıcı tarafından seçilen/başlatılan destekli toplantı sekmesi. `document_start` MAIN world yalnızca gerekli WebRTC hook'ları için; ayrı isolated content script mesaj köprüsü. Uzak kod yükleme, eval, gizli yakalama veya `<all_urls>` varsayılanı yok.
- Önce bağımsız WebRTC loopback demo, ardından izinli iki katılımcılı gerçek toplantıda hazır WAV ile outgoing PoC. `createMediaStreamDestination()` + `replaceTrack()` bir aday; platformun sender yönetimi, mute, rejoin, cihaz değişimi test edilmeli. Başarısızsa alternatif `getUserMedia` hook'u ayrı deney; sahte Windows cihazı oluşturulduğunu iddia etme.
- Giden hat: gerçek mikrofon track'ini kaydet/clone et -> AudioWorklet/PCM -> outgoing WS -> WAV -> yalnızca sentetik WebRTC audio track. Orijinal ve sentetik sesin aynı anda gitmesini önle. Video/screen-share track'lerine dokunma. Kullanıcı mute'u öncelikli; hata halinde dur ve sessiz kal, orijinal mikrofonu ancak açık kullanıcı tercihiyle geri aç.
- Gelen hat: öncelik uzak audio track'lerini ayrı yakalamak; mümkün değilse kullanıcı eylemiyle `tabCapture` + gerekirse offscreen. Çeviri çıkışını yakalanan kaynağa tekrar bağlama. Orijinal duyulma seviyesini açık kullanıcı seçimiyle kontrol et; video ve toplantı mute durumuna zarar verme.
- Service worker DOM/audio graph için kullanılmaz. Uzun ömürlü media bağlamı (offscreen veya sayfa) ve worker yaşam döngüsünü ayrı ele al. MAIN world ile extension bağlamı arasında MediaStream/ArrayBuffer paylaşımının otomatik çalıştığını varsayma; desteklenen mesajlaşmayı, kopyalama maliyetini ve CSP'yi test et. Sayfadan gelen mesajı güvenilir sayma; kaynak, tab/frame, tip, boyut ve durum doğrula.
- Localhost hedefini sabitle; arbitrary URL proxy, uzaktan inference veya telemetry ekleme. Browser local-network izinleri ve CSP nedeniyle bağlantı engellenirse güvenlik ayarlarını kapatma. Tarayıcıya açık üretim entegrasyonu öncesi backend oturum yetkilendirmesi, kısa ömürlü token, Origin doğrulaması (REST ve WS ayrı) ve izinli extension origin'leri ekipçe tasarlanmalı. Token'ı MAIN world'e veya loglara koyma.
- Her yön ayrı PCM encoder/queue/WS ve playback hedefi. Eklentinin aktif olduğu kullanıcıya görünür olmalı. Dur/sekme kapanışı/izin iptali/ağ hatasında track'leri, AudioContext, listener, timer ve bağlantıları temizle. Capturing remote audio ancak katılımcı bilgilendirmesi ve gerekli izinlerle.

## 6. Kod stili ve test

- Python mevcut stiline uyumlu type hints; async I/O, bloklayan ses/model işlemlerini event loop'tan çıkar. Kaynakları `finally` ile temizle. Hata mesajlarında kişisel konuşma içeriği veya anahtar yok.
- JS/TS'de açık veri tipleri ve küçük modüller; örnek `audio/pcm-encoder`, `transport/ws-client`, `platforms/meet`, `session`, `popup`. PoC'yi aşırı soyutlama. PCM resampling/saturation, JSON/binary pairing, stop/mute, reconnect ve kuyruk taşması için hedefli test ekle.
- Mevcut test komutları (repo kökü; model ready ve test session gerekli):

```powershell
docker compose exec backend python -m tests.test_streaming_websocket <id>
docker compose exec backend python -m tests.test_bidirectional_websocket <id>
docker compose exec backend python -m tests.test_streaming_transcript <id> 0
# Ayrı kayıt-açık test session ile: ... test_streaming_transcript <id> 1
# Yalnızca özel test session, EN SON; toplantıyı kapatır:
docker compose exec backend python -m tests.test_streaming_connections <id>
```

`<id>` yer tutucudur; PowerShell'de gerçek sayı kullan. Unit test altyapısı repoda varsa `python -m pytest` (dev requirements kurulu). Çalışan scriptleri kaldırma. Eklenti için test sonucu gerçek tarayıcı sürümü, platform, iki kullanıcı, iki yön ve bilinen sorunlarla kaydedilsin. Yerel demo veya mock başarısı gerçek platform desteği demek değildir.

## 7. Veri, güvenlik ve Git

`.env`, `data/database`, `data/weights`, `data/meetings`, ham ses, transcript, `node_modules`, derleme cache'i ve gizli token commit edilmez. Gitignore'u kontrol et. Kullanıcı kayıt tercihi varsayılan kapalı; izinsiz dosya/log kaydı yok. Model lisanslarını ve alınan dış kod lisanslarını koru; rakip kaynak kodunu lisans uyumunu değerlendirmeden kopyalama.

Feature branch + küçük commit + PR. Teslimde: değişen dosyalar, neyi koruduğun, çalıştırılan komutlar/sonuçlar, açık riskler ve gerekli takip adımları. Sahte test sonucu veya doğrulanmamış uyumluluk iddiası yok.
