# Meetlate

**Tamamen yerel yapay zekâ ile çift yönlü, sesli toplantı çevirisi.**

Meetlate, farklı dillerde konuşan kişilerin aynı toplantıda iletişim kurmasını sağlayan yerel bir toplantı çevirisi projesidir. Konuşma algılama, metne dönüştürme, çeviri ve ses üretimi kullanıcının bilgisayarında gerçekleşir. Toplantı sesleri harici bir yapay zekâ servisine gönderilmez. Toplantı platformunun kendi normal medya trafiği ise devam eder.

> **Geliştirme durumu:** Backend ve Windows Audio Bridge prototipi çalışıyor. Google Meet eklentisi, yerel web arayüzü ve toplantı sonrası AI raporları geliştirme aşamasında.

## Ürün hedefi ve son mimari kararı

- **Outgoing:** Kullanıcının mikrofonu → STT → çeviri → TTS → toplantının giden ses kanalı.
- **Incoming:** Karşı tarafın sesi → STT → çeviri → TTS → kullanıcının kulaklığı.
- İsteğe bağlı konuşma dökümü, toplantı özeti, kararlar ve görevler; ileride yerel RAG.
- Sürücü kurmadan toplantı entegrasyonu: Chrome/Edge için Manifest V3 tarayıcı eklentisi geliştirme kararı alındı. İlk doğrulama tek bir web toplantısı platformunda yapılacak (Google Meet önerilen PoC); diğer web platformları ayrı uyumluluk testleri gerektirir. Native masaüstü toplantı istemcileri bu yöntemin kapsamı dışındadır.
- Oturum, dil ve transkript yönetimi için React ile yerel bir web arayüzü geliştiriliyor. Eklenti toplantının ses köprüsüdür. AI backend kullanıcının bilgisayarında çalışır.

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
    UI[React web arayüzü] -. oturum ve ayarlar .-> REST[FastAPI REST]
    REST --> DB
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
| Web arayüzü | React, TypeScript, Vite |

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
├── frontend/                    # React web arayüzü
├── data/                        # Yerel DB, ağırlıklar ve raporlar
├── docker-compose.yml
├── .env                         # Yerel, Git'e eklenmez
├── README.md
└── AGENTS.md
```

Backend'de service katmanı kullanılmaz. Router → controller; model/schema veri sözleşmelerini, engines model çağrılarını, pipelines AI akışını, streaming ise canlı bağlantı yaşam döngüsünü yönetir. `StreamingPipeline` hem controller'dan hem tarayıcıdan bağımsız kalır. İki yöndeki bağlantılar aynı oturum kimliğini kullanır; her yönün kendi buffer ve kuyruğu vardır.

## Veritabanı mimarisi

Meetlate, yerel ve sunucusuz veri saklama için **SQLite** kullanır. Ayrı bir PostgreSQL veya MSSQL sunucusu kurulması gerekmez. Python tarafında asenkron SQLAlchemy ve `aiosqlite`, şema sürümlerini yönetmek için Alembic kullanılır.

| Bileşen | Görevi |
|---|---|
| `backend/src/database/` | Bağlantı, asenkron session yönetimi ve başlangıç işlemleri |
| `backend/src/models/` | SQLAlchemy ORM modelleri |
| `backend/src/schemas/` | HTTP istek ve yanıtlarının Pydantic şemaları |
| `backend/src/controllers/` | İş kuralları ve veritabanı işlemleri |
| `backend/migrations/` | Alembic şema değişiklikleri ve sürüm geçmişi |
| `data/database/localspeak.db` | Windows üzerinde saklanan SQLite dosyası (repo köküne göre) |
| `/data/database/localspeak.db` | Aynı dosyanın Docker içerisindeki yolu |

`./data:/data` volume eşlemesi sayesinde veritabanı container yeniden oluşturulduğunda da bilgisayarda kalır. Model ağırlıkları ve rapor dosyaları SQLite içine gömülmez; ayrı yerel klasörlerde saklanır.

### Tablolar ve ilişkiler (ERD)

Mevcut proje şemasında beş uygulama tablosu bulunmaktadır. Alembic ayrıca migration sürümünü izlemek için kendi `alembic_version` tablosunu oluşturur.

```mermaid
erDiagram
    sessions ||--o{ transcripts : contains
    sessions ||--o{ reports : produces
    sessions ||--o{ agent_runs : tracks
    sessions {
        INTEGER id PK
        TEXT title
        TEXT source_language
        TEXT target_language
        TEXT started_at
        TEXT ended_at
        TEXT status
        INTEGER save_transcript
        INTEGER generate_report
    }
    transcripts {
        INTEGER id PK
        INTEGER session_id FK
        TEXT direction
        TEXT speaker_label
        TEXT original_text
        TEXT translated_text
        INTEGER start_ms
        INTEGER end_ms
        TEXT created_at
    }
    reports {
        INTEGER id PK
        INTEGER session_id FK
        TEXT title
        TEXT format
        TEXT file_path
        TEXT status
        TEXT created_at
    }
    agent_runs {
        INTEGER id PK
        INTEGER session_id FK
        TEXT workflow_id
        TEXT agent_name
        TEXT status
        TEXT result_json
        TEXT error_message
        TEXT started_at
        TEXT ended_at
    }
    settings {
        INTEGER id PK
        TEXT source_language
        TEXT target_language
        TEXT microphone_device
        TEXT meeting_input_device
        TEXT speaker_device
        TEXT virtual_mic_device
        TEXT llm_model
        TEXT stt_model
        TEXT tts_config_json
        TEXT output_directory
        INTEGER save_transcript
        INTEGER auto_generate_report
    }
```

- `sessions` ana tablodur. Bir toplantının sıfır veya daha fazla transcript, rapor ve agent çalışma kaydı olabilir (1:N).
- `settings` bağımsız, tek satırlı bir tablodur (`id = 1`); oturumlara foreign key ile bağlanmaz.
- `session_id` alanları `sessions.id` değerine referans verir. ERD tasarımında `ON DELETE CASCADE` bulunur; bunun güncel migration'da da tanımlandığı doğrulanmalıdır. SQLite bağlantılarında `PRAGMA foreign_keys = ON` etkin olmalıdır. Cascade, yalnızca ilişkili veritabanı satırlarını kapsar; yerel rapor dosyalarını kendiliğinden silmez.
- Tarihler UTC ISO 8601 biçiminde `TEXT`, boolean değerler `INTEGER` (0/1), JSON içerikleri `TEXT` olarak saklanır.

### 1. `settings` — Uygulama ayarları

Uygulamanın varsayılan dil, model, cihaz ve gizlilik ayarlarını tutar. Başlangıçta `id=1` olan satır yoksa oluşturulur; mevcut ayarlar korunur.

| Alan | SQLite tipi | Açıklama |
|---|---|---|
| `id` | INTEGER (PK) | Tek satır; `1` |
| `source_language` | TEXT | Kullanıcının dili; ör. `tr` |
| `target_language` | TEXT | Karşı tarafın dili; ör. `en` |
| `microphone_device` | TEXT | Mikrofon seçimi (boş olabilir) |
| `meeting_input_device` | TEXT | Toplantı ses girişi seçimi (boş olabilir) |
| `speaker_device` | TEXT | Fiziksel ses çıkışı seçimi (boş olabilir) |
| `virtual_mic_device` | TEXT | Eski sanal cihaz yaklaşımından kalan, opsiyonel ayar |
| `llm_model` | TEXT | Ollama model adı; varsayılan `qwen3:8b` |
| `stt_model` | TEXT | Whisper modeli; varsayılan `small` |
| `tts_config_json` | TEXT | TTS yapılandırması; JSON nesnesi olarak yorumlanır |
| `output_directory` | TEXT | Yerel rapor/çıktı klasörü |
| `save_transcript` | INTEGER | Varsayılan konuşma kaydı tercihi (0/1) |
| `auto_generate_report` | INTEGER | Varsayılan otomatik rapor tercihi (0/1) |

Ayarlar `GET /api/settings` ve `PATCH /api/settings` üzerinden yönetilir. Fiziksel cihaz ayarları Windows Audio Bridge yaklaşımıyla ilişkilidir; tarayıcı eklentisi tarayıcının kendi `deviceId` değerlerini kullanır. PortAudio ID'leri ve tarayıcı ID'leri birbirinin yerine geçmez. Eklenti için sanal mikrofon sürücüsü kurulması veya `virtual_mic_device` alanının doldurulması gerekmez. Eklentiye özgü kalıcı cihaz ayarları gerekirse ekipçe kararlaştırılır; mevcut DB şeması kendiliğinden değiştirilmez.

### 2. `sessions` — Toplantı oturumları

Her başlatılan toplantının bilgilerini ve kayıt tercihlerini saklar. Mevcut backend aynı anda yalnızca bir aktif toplantıya izin verir.

| Alan | SQLite tipi | Açıklama |
|---|---|---|
| `id` | INTEGER (PK) | Toplantının benzersiz kimliği; WebSocket URL'sinde kullanılır |
| `title` | TEXT | Toplantı başlığı |
| `source_language` | TEXT | Kullanıcının toplantı dili |
| `target_language` | TEXT | Karşı tarafın toplantı dili |
| `started_at` | TEXT | Başlangıç tarihi, UTC |
| `ended_at` | TEXT / NULL | Bitiş tarihi; aktifken boş |
| `status` | TEXT | Ör. `active`, `completed`; diğer durumlar modelde tanımlanır |
| `save_transcript` | INTEGER | Bu toplantının konuşmalarını kaydetme izni |
| `generate_report` | INTEGER | Bu toplantı için rapor oluşturma tercihi |

Oturum başlatılırken dil ve kayıt ayarları `settings` üzerinden alınabilir veya istekte açıkça belirtilebilir. Kaynak ve hedef dil farklı olmalıdır. Rapor üretimi için transcript izni gerekir. Modeller hazır değilse toplantı başlatılmaz. `incoming` ve `outgoing` akışları **aynı oturum ID'sini** kullanır; ayrı toplantı oluşturmaz.

### 3. `transcripts` — Konuşma ve çeviri kayıtları

Bir toplantıda algılanan konuşma segmentinin orijinal ve çevrilmiş metnini saklar. Canlı WebSocket ve dosya yükleme pipeline'ı ortak `TranscriptController.save_translated_transcript()` metodunu kullanır.

| Alan | SQLite tipi | Açıklama |
|---|---|---|
| `id` | INTEGER (PK) | Konuşma kaydı kimliği |
| `session_id` | INTEGER (FK) | İlgili toplantı |
| `direction` | TEXT | `incoming` veya `outgoing` |
| `speaker_label` | TEXT / NULL | Otomatik kayıtlarda `self` (kullanıcı) veya `peer` (karşı taraf) |
| `original_text` | TEXT | Whisper tarafından algılanan metin |
| `translated_text` | TEXT | Qwen tarafından çevrilen metin |
| `start_ms` | INTEGER | Toplantının başlangıcına göre segment başlangıcı (ms) |
| `end_ms` | INTEGER | Toplantının başlangıcına göre segment bitişi (ms) |
| `created_at` | TEXT | Kaydın oluşturulma tarihi, UTC |

Örnek: TR–EN toplantısında `outgoing` Türkçe → İngilizce, `incoming` İngilizce → Türkçe anlamına gelir. `peer` etiketi gerçek konuşmacı tanıma/diarization sonucu değildir; akış yönünü belirtir. Zaman alanları konuşmaları kronolojik sıralamak ve ileride rapordaki bulguları konuşma segmentlerine bağlamak için kullanılabilir. Streaming zamanları, ilk frame'in sunucuya ulaşmasına göre hesaplanan yaklaşık zamanlardır.

`save_transcript=0` ise çeviri çalışmaya devam eder fakat otomatik transcript kaydı oluşturulmaz. Kayıt yapılmadan önce oturumun hâlâ aktif olduğu ve kayıt izninin geçerli olduğu transaction içinde kontrol edilir. Ham PCM frame'ler ve üretilen WAV dosyaları bu tabloya yazılmaz.

### 4. `reports` — Toplantı raporları (planlanan kullanım)

Toplantı sonrası üretilecek raporların metadata ve dosya yolu bilgilerini tutmak için tasarlanmıştır. Tablonun mevcut olması rapor üretim motorunun tamamlandığı anlamına gelmez.

| Alan | SQLite tipi | Açıklama |
|---|---|---|
| `id` | INTEGER (PK) | Rapor kimliği |
| `session_id` | INTEGER (FK) | Raporun ait olduğu toplantı |
| `title` | TEXT | Rapor başlığı |
| `format` | TEXT | Ör. `pdf`, `docx`, `txt`, `json`; gerçek izinli değerler ORM/migration'da tanımlanır |
| `file_path` | TEXT | Yerel rapor dosyasının yolu; üretim öncesi boş olabilme durumu modele bağlıdır |
| `status` | TEXT | Rapor üretim durumu |
| `created_at` | TEXT | Rapor kaydının oluşturulma zamanı |

Planlanan rapor içeriği toplantı özeti, kararlar, görevler ve ilgili transcript referanslarıdır. Üretilen belgeler `data/meetings/` altında tutulabilir; SQLite dosyanın içeriği yerine metadata ve yolu saklar.

### 5. `agent_runs` — Agentic AI çalışma kayıtları (planlanan kullanım)

Toplantı sonrası agent iş akışlarının izlenmesi için tasarlanmıştır. Canlı çeviri pipeline'ındaki Whisper/Qwen/Piper çağrıları bu agent iş akışının parçası değildir.

| Alan | SQLite tipi | Açıklama |
|---|---|---|
| `id` | INTEGER (PK) | Agent çalışma kaydı kimliği |
| `session_id` | INTEGER (FK) | İlgili toplantı |
| `workflow_id` | TEXT | Aynı agent iş akışına ait çalışmaları gruplandıran kimlik |
| `agent_name` | TEXT | Çalışan agent adı |
| `status` | TEXT | Çalışma durumu |
| `result_json` | TEXT / NULL | Yapılandırılmış agent sonucu |
| `error_message` | TEXT / NULL | Hata bilgisi |
| `started_at` | TEXT | Başlama zamanı |
| `ended_at` | TEXT / NULL | Tamamlanma zamanı |

Örneğin ileride özet, görev çıkarımı ve karar çıkarımı agent'ları aynı `workflow_id` ile ilişkilendirilebilir. Agentic AI ve RAG henüz tamamlanmadığından bu örnek bir hedef tasarımdır, çalışan özellik değildir.

### Veritabanı hangi aşamada kullanılıyor?

```mermaid
flowchart TD
    S[Uygulama başlangıcı] --> A[settings satırını hazırla]
    A --> B[Modelleri preload et]
    B --> C[Toplantı başlat: sessions]
    C --> D[Incoming ve outgoing WebSocket]
    D --> E[VAD / STT / LLM / TTS]
    E --> F{Transcript izni var mı?}
    F -->|Evet| G[Aktif oturumu tekrar kontrol et ve transcripts kaydı oluştur]
    F -->|Hayır| H[Kaydetme]
    G --> I[JSON ve WAV sonucunu istemciye ilet]
    H --> I
    I -. yeni konuşma .-> D
    C --> J[REST stop: oturumu tamamla]
    J -. planlanan .-> K[Agentic AI: agent_runs]
    K -. planlanan .-> L[Rapor üretimi: reports]
```

Gerçek zamanlı inference boyunca veritabanı transaction'ı açık tutulmaz. SQLite yazma işlemlerinde `BEGIN IMMEDIATE` kullanılarak aktif oturum/kayıt izni kontrollerinin ve ilgili yazmanın aynı transaction içinde yapılması hedeflenir. Bağlantı kayıtları, model hazır olma durumu ve canlı ses kuyrukları çalışma zamanında bellekte tutulur.

**Furkan için entegrasyon kuralı:** Tarayıcı eklentisi SQLite'a doğrudan erişmez. Oturum ve ayar işlemlerinde REST API, ses çevirisinde WebSocket kullanır. Transcript kaydı backend'in sorumluluğudur; eklenti aynı çeviriyi ayrıca DB'ye yazmaz. Rapor üretimi veya DB migration geliştirmesi ilk eklenti PoC'sinin kapsamı dışındadır.

### Veritabanını kurma ve inceleme

Backend kurulumu için aşağıdaki Alembic komutu, mevcut migration'ları yerel SQLite dosyasına uygular (Docker imajı ve `.env` hazırlanmış olmalıdır):

```powershell
docker compose run --rm backend alembic upgrade head
```

Çalışan backend'de migration sürümünü kontrol etmek için:

```powershell
docker compose exec backend alembic current
docker compose exec backend alembic heads
```

Tablo yapısını yalnızca okuyarak görmek için (DB mevcut olmalıdır):

```powershell
docker compose exec backend python -c "import sqlite3; c=sqlite3.connect('file:/data/database/localspeak.db?mode=ro', uri=True); print('\n\n'.join(r[0] for r in c.execute('SELECT sql FROM sqlite_master WHERE type=? AND sql IS NOT NULL ORDER BY name', ('table',))))"
```

Alternatif olarak [DB Browser for SQLite](https://sqlitebrowser.org/) ile `data/database/localspeak.db` dosyasını açabilirsin. Uygulama çalışırken elle kayıt değiştirme; inceleme için salt okunur erişimi tercih et. Verileri görüntülemek için API de kullanılabilir:

```powershell
Invoke-RestMethod http://localhost:8000/api/settings
Invoke-RestMethod http://localhost:8000/api/sessions
# 10 yerine kendi toplantı ID'ni kullan.
Invoke-RestMethod http://localhost:8000/api/transcripts/session/10 | ConvertTo-Json -Depth 5
```

Şema değişiklikleri ORM ve Alembic migration üzerinden yapılmalı, ekipçe incelenmeli ve ayrı bir geliştirme DB'sinde test edilmelidir. Mevcut veritabanı dosyasını silerek migration sorunlarını çözmeye çalışma. `data/database/` klasörü ve gerçek toplantı kayıtları Git'e eklenmez.

> Bu bölüm, mevcut `LocalSpeak_DB.drawio` ERD'si ve geliştirme sırasında paylaşılan controller/model sözleşmeleri temel alınarak yazılmıştır. Güncel repo migration'ları ve ORM modelleri bağımsız olarak incelenmediği için kesin nullability, CHECK/UNIQUE kısıtları, default değerler ve index'ler için `backend/src/models/` ile `backend/migrations/` kaynak alınmalıdır. Yukarıdaki salt okunur şema sorgusu gerçek kurulumla karşılaştırmak içindir.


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

### 4. Ollama kurulumu ve Qwen3 8B modelini hazırlama

Meetlate, çeviri için `qwen3:8b` modelini kullanır. Model Docker içerisinde değil, Windows üzerinde çalışan Ollama aracılığıyla çalıştırılır. Backend, Ollama'nın yerel HTTP API'sine bağlanır. API anahtarı, ücretli abonelik veya bulut modeli gerekmez.

#### 4.1. Ollama'yı Windows'a kur

1. [Ollama Windows indirme sayfasına](https://ollama.com/download/windows) git.
2. `OllamaSetup.exe` dosyasını indir ve çalıştır.
3. Kurulum tamamlandığında Ollama'yı aç. Normal kurulumda Ollama arka planda çalışır.
4. Yeni bir PowerShell terminali açarak kurulumu doğrula:

```powershell
ollama --version
```

Komut bulunamazsa terminali kapatıp yeniden aç. Gerekirse Ollama kurulumunu ve PATH ayarını kontrol et.

#### 4.2. Bulut özelliklerini kapat ve yerel sunucuyu başlat

Windows görev çubuğunun bildirim alanındaki Ollama simgesinden uygulamayı **Quit** ile tamamen kapat. Ardından PowerShell'de:

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

İlk komut ayarı kullanıcı hesabında kalıcı hale getirir; ikinci komut mevcut terminal için de uygular. `ollama serve` çalışırken bu terminal açık kalmalıdır. Alternatif olarak ayarı kaydettikten sonra Ollama'yı Başlat menüsünden yeniden açabilirsin; bu durumda ayrıca `ollama serve` çalıştırma.

Ollama zaten çalışıyorsa ikinci bir sunucu başlatmak port çakışmasına neden olabilir. Tek bir Ollama sunucusu yeterlidir. Yerel API adresi `http://127.0.0.1:11434` olacaktır.

#### 4.3. Qwen3 8B modelini indir

Ayrı bir PowerShell terminalinde:

```powershell
ollama pull qwen3:8b
ollama list
```

Model yaklaşık **5,2 GB** indirme gerektirir. Ollama kurulumu ve diğer modeller için de ek disk alanı gerekir. İndirme için internet bağlantısı gereklidir; model hazır olduktan sonra çeviri yerelde gerçekleşir.

`ollama list` çıktısında `qwen3:8b` görünmelidir. Modeli farklı bir adla indirme; Meetlate'in mevcut varsayılan model adı `qwen3:8b` olarak ayarlanmıştır. Ollama model dosyalarını kendisi yönetir; bunları Git'e veya `data/weights` klasörüne kopyalamak gerekmez.

#### 4.4. Modeli ve çeviriyi bağımsız test et

```powershell
ollama run qwen3:8b
```

Açılan sohbet ekranına örneğin şu isteği yaz:

```text
Translate into English. Return only the translation: Bugün toplantımıza başlıyoruz.
```

Modelin İngilizce yanıt üretmesi gerekir. Sohbetten çıkmak için `/bye` yaz. Bu test yalnızca Ollama'yı doğrular; Meetlate backend'inin çalıştığını henüz göstermez.

Model çalışırken ayrı terminalde GPU/CPU kullanımına bakabilirsin:

```powershell
ollama ps
```

GPU kullanımı donanım ve kullanılabilir bellek miktarına bağlıdır; GPU zorunlu değildir, ancak CPU'da çeviri daha yavaş olabilir.

#### 4.5. Ollama API'sini test et

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags

$body = @{
    model = "qwen3:8b"
    messages = @(
        @{
            role = "user"
            content = "Translate into English. Return only the translation: Merhaba, bugün nasilsiniz?"
        }
    )
    stream = $false
    think = $false
} | ConvertTo-Json -Depth 5

$response = Invoke-RestMethod -Method POST `
    -Uri "http://127.0.0.1:11434/api/chat" `
    -ContentType "application/json" `
    -Body $body

$response.message.content
```

Beklenen örnek: `Hello, how are you today?` (ifade birebir aynı olmak zorunda değildir). `think=false`, mevcut hızlı çeviri yaklaşımına uygun olarak düşünme çıktısını kapatır.

#### 4.6. Docker backend ile bağlantı

Repo kökündeki `.env` dosyasında şu değerler bulunmalıdır:

```dotenv
OLLAMA_BASE_URL=http://host.docker.internal:11434
OLLAMA_TIMEOUT=120
```

Docker içerisindeki `localhost` container'ın kendisini gösterdiği için Windows'ta çalışan Ollama'ya erişmek üzere `host.docker.internal` kullanılır. Tarayıcı eklentisi Ollama'ya doğrudan bağlanmaz; FastAPI backend'i kullanır.

6. adımdaki backend kurulumu tamamlandıktan sonra container'ın Ollama'ya ulaşabildiğini doğrula:

```powershell
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags', timeout=10).read().decode())"
```

Çıktıda `qwen3:8b` görünmelidir. Bağlantı başarısızsa Ollama'nın çalıştığını, Docker Desktop ağını ve `.env` değerini kontrol et. Docker erişimi için bind adresini değiştirmek gerekirse yalnızca gerekli erişime izin veren yapılandırmayı kullan; Ollama'nın kimlik doğrulamasız API'sini yerel ağa veya internete açık bırakma ve güvenlik duvarını kapatma.

Backend başladığında model preloading otomatik yapılır. `/api/models/status` çıktısında `ready` durumuna ve `llm_model=qwen3:8b` yapılandırmasına ulaşılması beklenir.

Resmî kaynaklar: [Windows kurulumu](https://docs.ollama.com/windows), [Qwen3 8B](https://ollama.com/library/qwen3:8b), [yerel çalışma ve yapılandırma](https://docs.ollama.com/faq), [Chat API](https://docs.ollama.com/api/chat).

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

### 7. Web arayüzünü başlat

```powershell
docker compose up -d --build frontend
```

Web arayüzünü tarayıcıda `http://127.0.0.1:5173` adresinden aç.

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
- Furkan: `browser_extension/` altında sürücüsüz web toplantısı ses entegrasyonu. [Google Meet gelen ve giden çevirisinin kurulumu ve test adımları](browser_extension/README.md).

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
- Hot-plug, uzun süreli kuyruk yönetimi, eklenti ve gerçek toplantı uyumluluğu ile rapor/agent geliştirme aşamasında.
- Proje ve üçüncü taraf lisanslarını yayımdan önce doğrula; lisans dosyası yoksa açık kaynak dağıtımı için ekipçe belirle.

## Teknik kaynaklar

- [Ollama](https://docs.ollama.com/) · [Qwen3](https://ollama.com/library/qwen3)
- [Faster Whisper small](https://huggingface.co/Systran/faster-whisper-small) · [Piper voices](https://huggingface.co/rhasspy/piper-voices)
- [Chrome Extensions MV3](https://developer.chrome.com/docs/extensions/) · [WebRTC replaceTrack](https://developer.mozilla.org/en-US/docs/Web/API/RTCRtpSender/replaceTrack)

> Bu onboarding, mevcut konuşmalarda paylaşılan mimari ve doğrulanmış test çıktılarından hazırlandı; güncel Git checkout'u bağımsız olarak incelenmedi. İlk kurulumda repo dosyalarını ve Swagger sözleşmesini karşılaştır, sapmaları PR'da düzelt.
