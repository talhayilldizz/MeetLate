# Meetlate

**Tamamen yerel yapay zekâ ile çift yönlü, sesli toplantı çevirisi.**

Meetlate, farklı dillerde konuşan kişilerin aynı toplantıda iletişim kurmasını hedefleyen bir masaüstü uygulaması projesidir. Konuşma algılama, metne dönüştürme, çeviri ve ses üretimi kullanıcının bilgisayarında gerçekleşir. Toplantı sesleri harici bir yapay zekâ servisine gönderilmez. Toplantı platformunun kendi normal medya trafiği ise devam eder.

> **Geliştirme durumu:** Backend ve Windows Audio Bridge prototipi çalışıyor. Tarayıcı eklentisi, masaüstü arayüzü ve toplantı sonrası AI raporları geliştirme aşamasındadır. Ürün henüz Google Meet/Zoom/Teams/Discord üzerinde doğrulanmış bir çift yönlü çeviri uygulaması değildir.

## Ürün hedefi ve son mimari kararı

- **Outgoing:** Kullanıcının mikrofonu → STT → çeviri → TTS → toplantının giden ses kanalı.
- **Incoming:** Karşı tarafın sesi → STT → çeviri → TTS → kullanıcının kulaklığı.
- İsteğe bağlı konuşma dökümü, toplantı özeti, kararlar ve görevler; ileride yerel RAG.
- Sürücü kurmadan toplantı entegrasyonu: Chrome/Edge için Manifest V3 tarayıcı eklentisi geliştirme kararı alındı. İlk doğrulama tek bir web toplantısı platformunda yapılacak (Google Meet önerilen PoC); diğer web platformları ayrı uyumluluk testleri gerektirir. Native masaüstü toplantı istemcileri bu yöntemin kapsamı dışındadır.
- React + Tauri masaüstü uygulaması hedefi değişmedi. Eklenti yalnızca tarayıcı ses köprüsüdür; AI backend yerelde kalır.

## Mimari

```mermaid
flowchart LR
    subgraph Browser[Tarayıcı - planlanan eklenti]
      MIC[Fiziksel mikrofon]
      REM[Karşı tarafın ses track'i]
      EXT[Browser Extension]
      SEND[Toplantının giden ses track'i]
      PLAY[Kulaklık]
      MIC --> EXT
      REM --> EXT
      EXT --> SEND
      EXT --> PLAY
    end
    subgraph Local[Bilgisayar - mevcut backend]
      WS[FastAPI WebSocket]
      VAD[Silero VAD + SpeechBuffer]
      Q[StreamingQueue]
      STT[Faster Whisper]
      LLM[Qwen3 8B / Ollama]
      TTS[Piper]
      DB[(SQLite / isteğe bağlı transcript)]
      WS --> VAD --> Q --> STT --> LLM --> TTS --> WS
      TTS -. kayıt izni varsa .-> DB
    end
    EXT <-->|localhost PCM / JSON + WAV| WS
    BR[Windows Audio Bridge - mevcut test istemcisi] <-->|localhost| WS
    UI[React + Tauri - planlanan] -. oturum ve ayarlar .-> WS
```

### Teknoloji yığını

| Katman | Teknoloji |
|---|---|
| Backend | Python 3.11 (Docker), FastAPI, Uvicorn |
| Veri | SQLAlchemy Async, aiosqlite, SQLite, Alembic |
| STT | faster-whisper, çok dilli `small`, CPU/int8 |
| VAD | Silero VAD, 32 ms PCM frame |
| Çeviri | Ollama, `qwen3:8b`, yerel inference |
| TTS | Piper, Türkçe DFKI ve İngilizce Lessac medium sesleri |
| Windows Audio Bridge | Python, sounddevice, NumPy, SoXR, websockets |
| Tarayıcı eklentisi | Manifest V3, Web Audio API, WebRTC (planlanan; TypeScript önerilir) |
| Masaüstü | React + Tauri (planlanan) |

### Depo yapısı

```text
LocalSpeak/                       # Depo/klasör adı farklı olabilir; ürün: Meetlate
├── backend/
│   ├── src/
│   │   ├── core/                 # Yapılandırma
│   │   ├── database/             # Async SQLite bağlantısı ve başlangıç
│   │   ├── models/               # ORM
│   │   ├── schemas/              # API şemaları
│   │   ├── controllers/          # İstek ve veri işlemleri
│   │   ├── routers/              # HTTP / WebSocket endpoint'leri
│   │   ├── engines/              # STT, LLM, TTS, VAD
│   │   ├── audio/                # SpeechBuffer
│   │   ├── pipelines/            # Speech-to-speech, streaming, queue, stages
│   │   ├── runtime/              # ModelManager, preloader, ConnectionManager
│   │   ├── streaming/            # AudioReceiver, ResultHandler, StreamProtocol, StreamSession
│   │   └── main.py
│   ├── migrations/
│   ├── tests/                    # Mevcut entegrasyon testleri
│   ├── requirements.txt
│   ├── alembic.ini
│   └── Dockerfile
├── audio_bridge/                 # Windows'ta Docker dışında çalışan test istemcisi
│   ├── src/                     # devices, microphone, speaker, websocket_client
│   └── requirements.txt
├── browser_extension/           # Furkan'ın geliştireceği yeni bileşen
├── frontend/                    # Planlanan React arayüzü
├── desktop/                     # Planlanan Tauri uygulaması
├── data/                        # Yerel DB, ağırlıklar ve raporlar
├── docker-compose.yml
├── .env                         # Yerel, Git'e eklenmez
├── README.md
└── AGENTS.md
```

Backend'de service katmanı kullanılmaz. Router → controller; model/schema veri sözleşmelerini, engines model çağrılarını, pipelines AI akışını, streaming ise canlı bağlantı yaşam döngüsünü yönetir. `StreamingPipeline` hem controller'dan hem tarayıcıdan bağımsız kalır. İki yöndeki bağlantılar aynı oturum kimliğini kullanır; her yönün kendi buffer ve kuyruğu vardır.

## Geliştirme ortamını kurma (Windows)

### 1. Gereksinimler

- Git ve GitHub repo erişimi (davet kabul edilmiş olmalı).
- Docker Desktop, Linux containers / WSL2.
- [Ollama for Windows](https://ollama.com/download/windows).
- Python 3.11 veya 3.12 (yalnızca host Audio Bridge için; backend Python'u Docker'dadır).
- Chrome veya Edge (eklenti testleri için); Node.js LTS ve npm, TypeScript derleme aracı seçilirse gerekir.
- Modeller için yeterli disk/RAM; Talha'nın RTX 4060 ortamında Qwen GPU, Whisper ve Piper CPU ile test edilmiştir. GPU zorunlu değildir ancak hız donanıma bağlıdır.

### 2. Depoyu çek

GitHub'da repo sayfasındaki **Code → HTTPS** adresini kopyala. PowerShell:

```powershell
# Gerçek repo URL'sini gir; örnekteki yer tutucuyu aynen kullanma.
$repo = Read-Host "GitHub repo HTTPS URL"
git clone $repo
# Klonlanan klasöre gir (ör. LocalSpeak)
cd LocalSpeak
git status
```

### 3. Yerel ortam değişkenleri

Repo kökünde `.env.example` varsa önce onu incele ve `.env` olarak kopyala. Yoksa aşağıdaki mevcut mimariye uygun örnekten `.env` oluştur. Dosya yolları Linux container içindir; `docker-compose.yml` içindeki mount'ları kontrol et.

```dotenv
DATA_DIR=/data
DATABASE_PATH=/data/database/localspeak.db
REPORTS_DIR=/data/meetings
WEIGHTS_DIR=/data/weights
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_TIMEOUT=120
STT_DEVICE=cpu
STT_COMPUTE_TYPE=int8
STT_CPU_THREADS=4
TTS_DEVICE=cpu
HF_HUB_OFFLINE=1
HF_HUB_DISABLE_TELEMETRY=1
TRANSFORMERS_OFFLINE=1
```

Compose beklenen yapı: `backend` servisi, `./backend:/app`, `./data:/data`, host portu `127.0.0.1:8000:8000`. Farklılık varsa checkout'taki config ve Compose dosyasını esas al. `.env` Git'e gönderilmez.

### 4. Ollama ve Qwen modelini hazırla

Ollama Windows'ta çalışmalı. Yerel kullanım için `OLLAMA_NO_CLOUD=1` ayarını Ollama sürecine uygula (Windows uygulaması zaten açıksa tamamen kapatıp tekrar başlat). PowerShell'den manuel çalıştırma örneği:

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Bu terminal açık kalsın. Ollama zaten çalışıyorsa ikinci `serve` açma; ayarını doğrula. Ayrı terminalde:

```powershell
ollama pull qwen3:8b
ollama list
Invoke-RestMethod http://localhost:11434/api/tags
```

Model indirme kurulum aşamasında internet gerektirir. Normal inference yerelde yapılır. Ollama'yı ağda herkese açma; container erişimini aşağıdaki backend testleriyle doğrula.

### 5. Whisper ve Piper ağırlıklarını indir

Ağırlıklar Git'e eklenmez. Aşağıdaki PowerShell komutları resmi model depolarından gerekli dosyaları indirir (Whisper'ın çok dilli `small` modeli, `small.en` değil).

```powershell
New-Item -ItemType Directory -Force data/weights/whisper/small, data/weights/tts, data/database, data/meetings | Out-Null

$whisper = "https://huggingface.co/Systran/faster-whisper-small/resolve/main"
foreach ($name in @("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")) {
    curl.exe -fL "$whisper/$name" -o "data/weights/whisper/small/$name"
    if ($LASTEXITCODE -ne 0) { throw "Whisper download failed: $name" }
}

$piper = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
foreach ($voice in @("tr_TR-dfki-medium", "en_US-lessac-medium")) {
    $path = if ($voice -eq "tr_TR-dfki-medium") { "tr/tr_TR/dfki/medium" } else { "en/en_US/lessac/medium" }
    foreach ($ext in @("onnx", "onnx.json")) {
        curl.exe -fL "$piper/$path/$voice.$ext" -o "data/weights/tts/$voice.$ext"
        if ($LASTEXITCODE -ne 0) { throw "Piper download failed: $voice.$ext" }
    }
}
```

Beklenen dosyalar:

```text
data/weights/whisper/small/{config.json,model.bin,tokenizer.json,vocabulary.txt}
data/weights/tts/tr_TR-dfki-medium.onnx
data/weights/tts/tr_TR-dfki-medium.onnx.json
data/weights/tts/en_US-lessac-medium.onnx
data/weights/tts/en_US-lessac-medium.onnx.json
```

İndirmelerin tamamlandığından emin ol. Model lisansları ayrı ayrı geçerlidir; dağıtımdan önce özellikle Piper ve ses modeli lisansları incelenmelidir.

### 6. Backend'i ayağa kaldır

Repo kökünde:

```powershell
docker compose build backend
docker compose run --rm backend alembic upgrade head
docker compose up -d backend
docker compose logs -f backend
```

`Ctrl+C` log takibini durdurur; `-d` ile çalışan container kapanmaz. Migration mevcut DB'yi günceller; geliştirici DB'si dışında çalıştırmadan önce yedek al.

Swagger: http://localhost:8000/docs

```powershell
Invoke-RestMethod http://localhost:8000/api/models/status
```

Model preloading başlangıçta otomatik yapılır; `loading` ise hazır olmasını bekle. `failed` ise container loglarını, ağırlık yollarını ve Ollama bağlantısını kontrol et. Gerekirse model yüklemeyi yeniden başlat:

```powershell
Invoke-RestMethod -Method POST 'http://localhost:8000/api/models/preload?force=false'
```

Model durumu `ready` olmadan toplantı başlatma. Aktif toplantı sırasında zorla yeniden model yükleme yapma.

## İlk canlı demo

### Oturum başlat

```powershell
$body = @{
    title = "Development test"
    source_language = "tr"
    target_language = "en"
    save_transcript = 0
    generate_report = 0
} | ConvertTo-Json
$session = Invoke-RestMethod -Method POST -Uri 'http://localhost:8000/api/sessions/start' -ContentType 'application/json' -Body $body
$id = $session.id
$session
```

409 alırsan `GET /api/sessions/active` ile mevcut toplantıyı kontrol et. Sadece sana ait, sonlandırmak istediğin test oturumunu `POST /api/sessions/{id}/stop` ile kapat veya uygun aktif oturumu kullan. Başka bir geliştiricinin oturumunu otomatik kapatma.

### Windows Audio Bridge (opsiyonel; eklenti için zorunlu değil)

Docker dışında, repo kökünde:

```powershell
python -m pip install -r audio_bridge/requirements.txt
python audio_bridge/src/devices.py
python audio_bridge/src/websocket_client.py $id --duration 60
```

Cihaz seçilmezse Windows varsayılan giriş/çıkışı kullanılır. Farklı cihaz gerekirse liste çıktısındaki güncel ID'leri `--mic` ve `--speaker` seçenekleriyle ver. ID'ler bilgisayara ve takılı aygıtlara göre değişir; kalıcı kimlik değildir. Kulaklıkla Türkçe konuş ve cümleler arasında kısa sessizlik bırak. İngilizce ses duyulmalıdır. Bu demo gerçek toplantıya ses enjekte etmez.

```powershell
# Yalnızca örnek; kendi cihaz ID'lerini kullan.
python audio_bridge/src/websocket_client.py $id --mic 14 --speaker 13 --duration 30
```

### Backend regresyon testleri

```powershell
docker compose exec backend python -m tests.test_streaming_websocket $id
docker compose exec backend python -m tests.test_bidirectional_websocket $id
docker compose exec backend python -m tests.test_streaming_transcript $id 0
```

`save_transcript=1` olan ayrı test oturumu için `test_streaming_transcript <id> 1` çalıştır. `test_streaming_connections <id>` bağlantı kapatma testi oturumu sonlandırır; yalnızca özel test oturumunda en son çalıştır. Mevcut scriptler entegrasyon testidir; varsa pytest unit testleri `docker compose exec backend python -m pytest` ile çalıştırılabilir (dev bağımlılıkları kurulu olmalı).

Oturumu kapat:

```powershell
Invoke-RestMethod -Method POST "http://localhost:8000/api/sessions/$id/stop"
```

## API özeti

| Metot | Yol | Amaç |
|---|---|---|
| GET | `/api/models/status` | Model hazır olma durumu |
| POST | `/api/models/preload` | Yerel modelleri hazırla |
| GET/PATCH | `/api/settings` | Uygulama ayarları |
| POST | `/api/sessions/start` | Toplantı başlat |
| GET | `/api/sessions/active` | Aktif toplantıyı öğren |
| GET | `/api/sessions/{id}` | Oturum detayları |
| POST | `/api/sessions/{id}/stop` | Oturumu ve aktif akışlarını sonlandır |
| POST | `/api/pipeline/translate-audio` | Multipart ses dosyası çevirisi |
| GET | `/api/transcripts/session/{id}` | İzinli konuşma kayıtları |
| WS | `/api/streaming/{id}/{direction}` | Canlı ses çevirisi |

Swagger ve güncel router/schema kodu kesin API kaynağıdır.

### Eklenti için WebSocket sözleşmesi

- `ws://127.0.0.1:8000/api/streaming/{session_id}/outgoing`: source → target (TR → EN).
- `ws://127.0.0.1:8000/api/streaming/{session_id}/incoming`: target → source (EN → TR).
- Aynı session ID ile iki ayrı bağlantı; aynı yön için ikinci bağlantı reddedilir.
- İlk sunucu mesajı `stream_ready`. Ardından **binary PCM signed 16-bit little-endian, 16000 Hz, mono, 512 sample = 1024 byte = 32 ms**. WAV header, WebM/Opus, base64 veya JSON frame gönderilmez.
- Sunucu olayları: `speech_start`, `speech_end`, `speech_discarded`, `translation_completed`, `translation_failed`, `queue_full`, `error`, `stream_end`.
- `translation_completed` JSON'u `original_text`, `translated_text`, `metrics`, zaman alanları ve varsa `audio_size`, `audio_format: "wav"` içerir. Hemen ardından gelen ayrı binary mesaj WAV'dır. `binaryType="arraybuffer"` kullan; boyutu doğrula ve oynatma sırasını koru.
- İstemcinin `stop` düz metni o WebSocket'i flush edip kuyruğu boşaltır; `stream_end` / `client_stopped` beklenir. REST session stop tüm bağlantıları sonlandırır (`meeting_ended`); bekleyen işler iptal edilebilir. Stream stop toplantıyı tek başına kapatmaz.
- `1008` geçersiz/inaktif oturum, yön veya duplicate bağlantı; `1013` modeller hazır değil; `1011` beklenmeyen sunucu hatası. Normal kapanış `1000`.

## Ekip ve geliştirme akışı

- Talha: mevcut AI backend, Windows Audio Bridge ve ana entegrasyon koordinasyonu.
- Furkan: `browser_extension/` altında sürücüsüz web toplantısı ses entegrasyonu; ilk PoC, iki yönlü WebSocket istemcisi ve uyumluluk testleri. Ayrıntılar ayrı eklenti görev dokümanında.

```powershell
git switch -c feat/browser-extension
# Küçük ve çalışır değişiklikler yap, test et.
git add browser_extension/
git commit -m "feat: add browser extension audio integration"
git push -u origin feat/browser-extension
```

Pull request aç; değişiklik özeti, test edilen tarayıcı/platform, bilinen kısıtlar ve test sonuçlarını yaz. Backend protokol değişikliği gerekirse Talha ile önceden koordine et. `AGENTS.md` kurallarını takip et.

## Gizlilik ve bilinen sınırlar

- Varsayılan kayıt kapalı; kullanıcı izni olmadan transcript veya rapor saklanmaz. Toplantı katılımcılarını çeviri/kayıt konusunda bilgilendir. Ses loglarını ve kişisel konuşma verilerini repoya koyma.
- `.env`, model dosyaları, DB, raporlar ve geçici ses dosyalarını commit etme.
- Localhost tek başına yetkilendirme değildir. Tarayıcı entegrasyonu dağıtılmadan önce oturum token'ı, Origin/izin doğrulaması ve CORS/WS güvenliği eklenmeli; wildcard CORS veya tarayıcı güvenliğini kapatmak çözüm değildir.
- Backend mevcut prototipte tek aktif oturum ve tek worker varsayar; eşzamanlı üretim ölçeklendirmesi doğrulanmamıştır.
- Gerçek mikrofon denemesinde üç segmentin pipeline süresi 1.19–1.33 sn ölçüldü; bu uçtan uca toplantı gecikmesi değildir. VAD, aktarım ve oynatma eklenir.
- Hot-plug, uzun süreli kuyruk yönetimi, eklenti ve gerçek toplantı uyumluluğu, rapor/agent ve masaüstü paketleme henüz tamamlanmadı.
- Proje ve üçüncü taraf lisanslarını yayımdan önce doğrula; lisans dosyası yoksa açık kaynak dağıtımı için ekipçe belirle.

## Teknik kaynaklar

- [Ollama](https://docs.ollama.com/) · [Qwen3](https://ollama.com/library/qwen3)
- [Faster Whisper small](https://huggingface.co/Systran/faster-whisper-small) · [Piper voices](https://huggingface.co/rhasspy/piper-voices)
- [Chrome Extensions MV3](https://developer.chrome.com/docs/extensions/) · [WebRTC replaceTrack](https://developer.mozilla.org/en-US/docs/Web/API/RTCRtpSender/replaceTrack)

> Bu onboarding, mevcut konuşmalarda paylaşılan mimari ve doğrulanmış test çıktılarından hazırlandı; güncel Git checkout'u bağımsız olarak incelenmedi. İlk kurulumda repo dosyalarını ve Swagger sözleşmesini karşılaştır, sapmaları PR'da düzelt.
