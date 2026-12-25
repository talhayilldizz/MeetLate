<div align="center">
  <img src="frontend/src/assets/logo-meet.png" alt="Meetlate logosu" width="88">
  <h1>Meetlate</h1>
  <p><strong>Local AI Meeting Translator & Meeting Intelligence</strong></p>
  <p>Google Meet için çift yönlü sesli çeviri, yerel model yönetimi ve çok ajanlı toplantı analizi.</p>
  <p>
    <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-26845B"></a>
    <img alt="Python" src="https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white">
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-REST%20%26%20WebSocket-009688?logo=fastapi&logoColor=white">
    <img alt="React" src="https://img.shields.io/badge/React-TypeScript-087EA4?logo=react&logoColor=white">
    <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
    <img alt="Ollama" src="https://img.shields.io/badge/Ollama-Local%20LLM-303030">
    <img alt="Status" src="https://img.shields.io/badge/Status-Active%20Development-26845B">
  </p>
  <p><a href="#ekran-görüntüleri">Ekran görüntüleri</a> · <a href="#kurulum">Kurulum</a> · <a href="#model-yönetimi">Model yönetimi</a> · <a href="#mimari">Mimari</a> · <a href="#api">API</a> · <a href="#testler">Testler</a></p>
</div>

## Proje hakkında

Meetlate, Google Meet görüşmelerinde Türkçe ve İngilizce arasında iki yönlü sesli çeviri yapar. Türkçe konuştuğunda karşı taraf İngilizce çeviriyi Meet üzerinden duyar. Karşı taraf İngilizce konuştuğunda Türkçe çeviri senin kulaklığında veya hoparlöründe çalar.

Web arayüzünde dil yönünü, konuşma tanıma modelini ve kayıt tercihini seçersin. Tarayıcı eklentisi sesi alır ve çeviriyi doğru yönde oynatır. Konuşma tanıma, çeviri, seslendirme ve toplantı analizi bilgisayarında çalışır. Transkripti kaydetmeyi seçersen görüşme sonrasında özet, yapılacak işler, kararlar ve ana konuları içeren bir rapor oluşturabilirsin.

> **Geliştirme durumu** · Meetlate aktif geliştirme aşamasında. Geliştirici ortamında çift yönlü görüşme, Whisper Turbo indirme, model seçimi ve silme denendi. Temiz kurulum ve tüm sağlayıcılarda indirme ve iptal testleri henüz tamamlanmadı.

## Ekran görüntüleri

| Genel bakış | Toplantı başlatma | Toplantılar | Meet eklentisi |
| :---: | :---: | :---: | :---: |
| [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/overview-dashboard.png" alt="Toplantı başlatma ve sistem durumu" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/overview-dashboard.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meeting-activity.png" alt="Toplantı başlığı, çeviri yönü ve yerel kayıt seçimi" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meeting-activity.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meetings.png" alt="Toplantı geçmişi ve arama filtreleri" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meetings.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meet-extension.png" alt="Google Meet’te iki yönlü çeviri açıkken eklenti paneli" width="140">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/meet-extension.png) |

| Transkriptler | Raporlar | Modeller | Ayarlar |
| :---: | :---: | :---: | :---: |
| [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/transcripts.png" alt="Örnek görüşmenin Türkçe ve İngilizce konuşma dökümü" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/transcripts.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/reports.png" alt="Toplantı özeti, transkript referansları ve kararlar" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/reports.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/models.png" alt="Donanım bilgileri ve Whisper modelleri" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/models.png) | [<img src="https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/settings.png" alt="Çeviri dilleri, yerel kayıt ve otomatik rapor tercihleri" width="160">](https://raw.githubusercontent.com/talhayilldizz/MeetLate/2707474a6047d719f78d7343ec780177e47e7716/docs/screenshots/settings.png) |

## Temel özellikler

| Özellik | Açıklama |
|---|---|
| Çift yönlü sesli çeviri | Google Meet mikrofonu ve sekme sesi için bağımsız gelen/giden ses akışları |
| Streaming ve Early TTS | Çeviri tamamlanmadan hazır cümlelerin seslendirilmesi |
| Yerel yapay zekâ | Faster Whisper, TranslateGemma, Piper ve Qwen3 ile cihaz üzerinde inference |
| Model yönetimi | Model kataloğu, kurulum tespiti, indirme, iptal, seçim, silme ve kalıcı indirme geçmişi |
| Donanım bilgileri | Backend ortamının CPU/RAM bilgileri ve erişilebiliyorsa NVIDIA GPU/VRAM verileri |
| Ollama model geçişleri | Çeviri ve rapor modellerinin sıralı yüklenmesi/boşaltılması |
| Toplantı zekâsı | Dört uzman LLM ajanı ve deterministik rapor birleştirme |
| Yerel kayıt | İsteğe bağlı orijinal/çevrilmiş transkriptler, Markdown ve JSON raporları |
| Web yönetim paneli | Overview, Meetings, Transcripts, Reports, Models ve Settings |

<a id="geliştirme-ortamını-kurma-windows"></a>

## Kurulum

### 1. Gereksinimler

- Windows, Git ve Docker Desktop (Linux container modu).
- [Ollama for Windows](https://ollama.com/download/windows).
- Chrome veya Edge; eklenti manifestinde minimum Chrome sürümü 116.
- Model ağırlıkları için yeterli disk alanı ve seçilen modellere uygun RAM/VRAM.
- Node.js 24 yalnızca host üzerinde frontend/eklenti geliştirme ve test için; Python 3.11/3.12 yalnızca bağımsız Windows Audio Bridge için gerekir.

Geliştirme ortamında NVIDIA RTX 4060 8 GB kullanılmıştır. Bu donanım bir minimum sistem gereksinimi değildir. Mevcut yapılandırmada STT ve TTS CPU üzerinde, Ollama modelleri ise donanım desteğine göre GPU üzerinde çalışır.

### 2. Depoyu klonla

```powershell
git clone https://github.com/talhayilldizz/MeetLate.git
Set-Location MeetLate
```

Mevcut kurulumu güncelliyorsan önce yerel değişikliklerini ve veritabanını yedekle.

### 3. Ollama'yı başlat

Ollama'yı kur. Bulut kullanımını kapatmak için sunucuyu aşağıdaki ortam değişkeni ile başlat. Ollama zaten çalışıyorsa önce görev çubuğundaki uygulamadan çık; bu terminali açık tut.

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Başka bir PowerShell terminalinde erişimi kontrol et:

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

Modelleri sonraki adımda web arayüzünden indirebilirsin. Ollama bağlantısı kurulamıyorsa [sorun giderme](#sorun-giderme) bölümüne bak.

### 4. Ortam değişkenlerini oluştur

Repo kökünde `.env` dosyasını oluştur. Docker, yerel `data/` dizinini backend içinde `/data` olarak bağlar. Windows üzerinde çalışan Ollama'ya `host.docker.internal` üzerinden erişilir.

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

Normal inference yerel model dosyalarını kullanır. İlk indirme için internet gerekir; model indirme görevleri gerektiğinde ağ erişimi kullanır. `STT_CPU_THREADS` donanımına göre ayarlanabilir. GPU destekli Whisper kurulumu bu sürümün varsayılanı değildir.

### 5. Uygulamayı başlat

```powershell
New-Item -ItemType Directory -Force data/database, data/meetings, data/weights | Out-Null
docker compose build backend frontend
docker compose run --rm backend alembic upgrade head
docker compose up -d backend frontend
```

| Adres | Kullanım |
|---|---|
| [localhost:5173](http://localhost:5173/) | Meetlate web arayüzü |
| [Models](http://localhost:5173/#/models) | Model yönetim paneli |
| [localhost:8000/docs](http://localhost:8000/docs) | Swagger / REST API |
| [localhost:8000/health](http://localhost:8000/health) | Backend sağlık kontrolü |

İlk açılışta modeller eksikse otomatik preload başarısız olabilir. Bu durumda eksik modelleri aşağıdaki adımlarla kurup tekrar hazırlamak gerekir.

### 6. Modelleri web arayüzünden kur

[Models](http://localhost:5173/#/models) sayfasına gir. Her indirme tamamlandıktan sonra sıradaki modeli indir:

1. **TranslateGemma 4B** — canlı çeviri.
2. **Qwen3 8B** — toplantı raporları.
3. **Piper Turkish** ve **Piper English** — ses sentezi.
4. **Whisper Small** — yeni veritabanının varsayılan STT modeli. İstersen diğer Whisper modellerini de indir.
5. Farklı bir kurulu Whisper modeli istiyorsan **Select** ile seç; yeni model hazırlanır ve başarılı olursa seçim kaydedilir.
6. **Prepare Models** ile hazırlığı başlat. Model durumu `ready` olduğunda ve aktif oturum/iş bulunmadığında görüşmeye geç.

Ollama indirme sorunu yaşanırsa alternatif olarak Windows terminalinde:

```powershell
ollama pull translategemma:4b
ollama pull qwen3:8b
```

Web arayüzünü yenileyerek model envanterini kontrol et. Piper ve Whisper için otomatik indirme başarısızsa backend loglarını incele; eksik kurulumları yeniden denemeden önce [sorun giderme](#sorun-giderme) bölümüne bak.

### 7. Tarayıcı eklentisini yükle

Chrome'da `chrome://extensions`, Edge'de `edge://extensions` sayfasına git. **Geliştirici modu → Paketlenmemiş öğe yükle** ile [browser_extension](browser_extension/) klasörünü seç ve açık Meet sekmesini yenile.

[Eklenti kurulumu, ses akışı ve doğrulama adımları](browser_extension/README.md)

## Google Meet ile ilk görüşme

1. **Overview** sayfasında dil yönünü seç. Rapor istiyorsan **Save transcript locally** seçeneğini aç. Otomatik rapor için oturumu başlatmadan önce **Settings** sayfasında **Automatic meeting reports** ayarını etkinleştir.
2. **Start meeting** ile Meetlate oturumunu aç. Google Meet görüşmesine katıl. Tarayıcı araç çubuğundaki Meetlate simgesinden **Meet panelini aç**, ardından panelde **Çeviriyi başlat** düğmesine bas.
3. **İki yönlü çeviri açık** durumunu bekle. Türkçe → İngilizce ayarında sen Türkçe konuşup kısa bir ara verdiğinde karşı taraf İngilizce çeviriyi duymalı. Karşı taraf İngilizce konuştuğunda cihazında Türkçe çeviri çalmalı.
4. **Çeviriyi durdur** ile eklentinin ses bağlantılarını kapat. Fiziksel mikrofona dönmek için panelde beliren **Toplantı mikrofonuna dön** seçeneğini kullan. Meetlate oturumunu tamamlamak için web arayüzünde **End meeting** düğmesine bas.
5. Kayıtlı metinleri **Transcripts** ekranında aç. **Reports** ekranında otomatik raporu bekle veya **Generate Report** ile manuel üretim başlat. Rapor için tamamlanmış bir oturum ve en az bir kayıtlı transkript segmenti gerekir. Qwen3 ile rapor üretilirken yeni toplantı başlatılamaz. TranslateGemma tekrar `ready` olduğunda yeni görüşmeye geçebilirsin.

Görüşmeden önce katılımcıları çeviri ve varsa kayıt hakkında bilgilendir. Yerel oynatma Windows’un varsayılan ses çıkışını kullanır. [İki katılımcılı canlı test](browser_extension/README.md)

## Model yönetimi

**Models** ekranında altı Whisper modeli, iki Piper sesi ve iki Ollama modeli bulunur. Konuşma tanıma için bir Whisper modeli seçersin. Çeviri ve rapor üretimi için kullanılan modeller sabittir.

| Model | Sağlayıcı | Kullanım | Seçim |
|---|---|---|---|
| Whisper Tiny | Faster Whisper | Düşük kaynak kullanımı | Seçilebilir |
| Whisper Base | Faster Whisper | Hafif STT | Seçilebilir |
| Whisper Small | Faster Whisper | Hız odaklı STT, varsayılan | Seçilebilir |
| Whisper Medium | Faster Whisper | Hız/doğruluk dengesi | Seçilebilir |
| Whisper Large-v3 | Faster Whisper | Daha yüksek kaynak ihtiyacı | Seçilebilir |
| Whisper Turbo | Faster Whisper | Optimize edilmiş STT | Seçilebilir |
| TranslateGemma 4B | Ollama | TR ↔ EN çeviri | Sabit / zorunlu |
| Qwen3 8B | Ollama | Toplantı analizi | Sabit / zorunlu |
| Piper Turkish | Piper | `tr_TR-dfki-medium` | Sabit / zorunlu |
| Piper English | Piper | `en_US-lessac-medium` | Sabit / zorunlu |

### Model kurulumu ve seçimi

Birden fazla Whisper modeli kurabilirsin. Envanterde `installed` kurulumun algılandığını, `selected` modelin ayarlarda seçildiğini gösterir. Toplantıya başlamadan önce `/api/models/status` yanıtında `status` değerinin `ready` olduğunu kontrol et.

Aşağıdaki üç yol **Models** ekranından başlar. Tüm istekler `/api` ön ekini kullanır. Kesikli ok, indirme sırasında SQLite’a yazılan ilerlemeyi gösterir.

```mermaid
flowchart TB
    ui("Models · React ve TanStack Query"):::client
    ui -->|GET /models/inventory| inventory["ModelController<br/>Kurulumu denetle"]
    ui -->|POST /models/downloads| job["DownloadManager<br/>Tek aktif görev"]:::core
    ui -->|PATCH /settings| select["SettingsController<br/>Whisper seçimi"]
    inventory --> scan["ModelDiscovery<br/>Yerel dosyalar ve Ollama"]
    scan --> result["Kurulum durumu<br/>ve seçili model"]:::local
    job --> slot{"Toplantı ve ses<br/>bağlantıları kapalı mı?"}
    slot -->|Evet| download["Whisper · Piper · Ollama<br/>Sağlayıcıya göre indir"]:::model
    slot -->|Hayır| busy["Görev başarısız"]:::fail
    job -.->|İlerleme| history[("SQLite<br/>model_downloads")]:::disk
    select --> test["ModelManager<br/>Hazırlığı sına"]
    test -->|Hazır| prefs[("SQLite<br/>settings")]:::disk
    test -->|Hata| retry["Önceki ayarlarla<br/>yeniden hazırla"]:::fail
    classDef core fill:#114953,stroke:#0E434D,stroke-width:2px,color:#FFFFFF
    classDef client fill:#E5F1FF,stroke:#6495C1,color:#123858
    classDef local fill:#DFF5EE,stroke:#4A9D8D,color:#104B43
    classDef model fill:#EEE9FF,stroke:#9983CD,color:#382768
    classDef disk fill:#FFF1D7,stroke:#D2A258,color:#663B0C
    classDef fail fill:#FFEBE9,stroke:#D47870,color:#842B25
```

| İşlem | Backend davranışı |
|---|---|
| Envanter | `ModelDiscovery` yerel dosyaları ve Ollama listesini kontrol eder. Her model için `installed`, `missing`, `incomplete` veya `unknown` döndürür. |
| İndirme | `DownloadManager` aynı anda tek görev çalıştırır. `model_download_slot` indirme başlamadan önce toplantı ve bağlantı durumunu tekrar kontrol eder. Ollama kendi deposunu yönetir. Whisper ve Piper dosyaları önce geçici dizine iner. `DownloadHistory` ilerlemeyi SQLite’a yazar. |
| Seçim | `SettingsController` kurulu Whisper modelini hazırlar. Başarılı olursa seçimi kaydeder. Hazırlık hatasında önceki yapılandırmayı yeniden yüklemeyi dener. |
| Silme | Backend seçili, bellekte yüklü veya zorunlu modellerin silinmesini engeller. Silme işlemi yalnızca Whisper için desteklenir. |
| Donanım | `HardwareDetector` backend konteynerinin görebildiği CPU ve RAM bilgilerini okur. NVIDIA bilgileri için `nvidia-smi` gerekir. |

İndirme görevi `pending` durumunda başlar. İndirme sürerken `downloading`, işlem bitince `completed` veya `failed` görünür. İptal sırasında `cancelling`, iptal tamamlandığında `cancelled` döner. Backend yeniden başladığında yarım kalan görevleri `interrupted` olarak işaretler.

[Model kataloğu](backend/src/runtime/model_catalog.py) · [Kurulum kontrolü](backend/src/runtime/model_discovery.py) · [İndirme yönetimi](backend/src/runtime/downloads/) · [Model seçimi](backend/src/controllers/settings_controller.py)

## Mimari

[Model yönetimi](#model-kurulumu-ve-seçimi) · [Canlı ses akışı](#canlı-ses-akışı) · [Model geçişleri](#ollama-model-geçişleri) · [Toplantı analizi](#toplantı-sonrası-çok-ajanlı-analiz) · [Veri modeli](#veri-modeli-ve-yerel-depolama)

React uygulaması Windows’taki tarayıcıda çalışır. Docker Compose iki servis başlatır. `frontend` konteynerindeki Vite arayüzü sunar ve REST isteklerini `backend` konteynerine iletir. Google Meet eklentisi ve Audio Bridge doğrudan FastAPI’ye bağlanır.

**Düz oklar** istekleri ve veri aktarımını, **kesikli oklar** ortak kilidi kullanan işlemleri gösterir. Ses bağlantılarında çift uçlu oklar, gönderilen PCM karelerini ve geri dönen WAV parçalarını temsil eder.

```mermaid
flowchart TB
    subgraph clients["Windows · İstemciler"]
        react("Tarayıcı<br/>React uygulaması"):::client
        meet("Google Meet<br/>MV3 eklentisi"):::client
        bridge("Audio Bridge<br/>Windows istemcisi"):::client
    end

    subgraph compose["Docker Compose · Linux konteynerleri"]
        subgraph front["frontend · Node.js"]
            vite["Vite · 5173<br/>Arayüz ve API proxy"]:::client
        end

        subgraph back["backend · FastAPI · 8000"]
            rest["REST API<br/>Oturum ve ayarlar"]:::core
            ws["StreamingController<br/>WebSocket"]:::core

            subgraph management["Model Management System"]
                ctl["ModelController<br/>ModelCatalog · ModelDiscovery"]
                dl["DownloadManager<br/>Whisper · Piper · Ollama"]:::local
                manager["ModelManager<br/>Hazırlık ve geçiş"]:::local
                history["DownloadHistory<br/>İlerleme ve durum"]
                ctl --> dl
                ctl --> manager
                dl --> history
            end

            subgraph reports["Toplantı analizi"]
                task["ReportTaskManager"]
                workflow["ReportWorkflow"]
                orch["AgentOrchestrator"]
                agents["Analiz ajanları<br/>OllamaEngine"]:::model
                task --> workflow --> orch --> agents
            end

            subgraph audio["Canlı çeviri"]
                stream["StreamSession<br/>StreamingPipeline"]
                engine["Silero VAD · Whisper<br/>Piper"]:::local
                translate["TranslationEngine<br/>TranslateGemmaEngine"]:::model
                stream --> engine
                stream --> translate
            end

            lock{{"model_lifecycle_lock<br/>Ortak işlem kilidi"}}:::guard
            rest --> ctl
            rest --> task
            task -->|Model geçişi| manager
            ws --> stream
            dl -.->|model_download_slot| lock
            task -.->|report_model_slot| lock
            ctl -.->|Hazırlık ve silme| lock
            ws -.->|Bağlantı kaydı| lock
        end
    end

    subgraph host["Windows · Yerel servis ve kalıcı veriler"]
        db[("SQLite · localspeak.db<br/>Oturumlar · model_downloads")]:::disk
        weights["data/weights<br/>Whisper ve Piper"]:::disk
        ollama["Ollama · 11434<br/>TranslateGemma 4B ve Qwen3 8B"]:::model
    end

    react -->|REST /api| vite
    vite -->|backend:8000| rest
    meet -->|Aktif oturum| rest
    meet <-->|İki WebSocket| ws
    bridge <-->|WebSocket| ws

    history --> db
    dl -->|Whisper ve Piper| weights
    dl -->|/api/pull| ollama
    manager -->|Hazırla ve boşalt| ollama
    agents -->|Qwen3| ollama
    translate -->|TranslateGemma| ollama

    style clients fill:transparent,stroke:#7598B4,stroke-dasharray:5 4
    style compose fill:transparent,stroke:#638CC0,stroke-width:2px
    style front fill:transparent,stroke:#7598B4
    style back fill:transparent,stroke:#529990,stroke-width:2px
    style management fill:transparent,stroke:#529990,stroke-dasharray:4 3
    style reports fill:transparent,stroke:#9983CD,stroke-dasharray:4 3
    style audio fill:transparent,stroke:#529990,stroke-dasharray:4 3
    style host fill:transparent,stroke:#C59650,stroke-dasharray:5 4
    classDef core fill:#114953,stroke:#0E434D,stroke-width:2px,color:#FFFFFF
    classDef client fill:#E5F1FF,stroke:#6495C1,color:#123858
    classDef local fill:#DFF5EE,stroke:#4A9D8D,color:#104B43
    classDef model fill:#EEE9FF,stroke:#9983CD,color:#382768
    classDef disk fill:#FFF1D7,stroke:#D2A258,color:#663B0C
    classDef guard fill:#FCE7EE,stroke:#C36584,stroke-width:2px,color:#70243F
```

| Bileşen | Çalıştığı yer ve bağlantıları |
|---|---|
| [React](frontend/src/App.tsx) ve [Vite](frontend/vite.config.ts) | Tarayıcı `127.0.0.1:5173` üzerinden arayüzü yükler. Vite, `/api` isteklerini Docker ağında `http://backend:8000` adresine yönlendirir. |
| [Meet eklentisi](browser_extension/transport/background.mjs) ve [Audio Bridge](audio_bridge/src/websocket_client.py) | Eklenti `GET /api/sessions/active` ile oturumu bulur ve iki yön için ayrı WebSocket açar. Audio Bridge, test oturumunun kimliğini komut satırından alır. İkisi de `127.0.0.1:8000` adresini kullanır. |
| [Ses motorları](backend/src/engines/) | Silero konuşmayı algılar, Faster Whisper metne dönüştürür ve Piper çeviriyi seslendirir. Üçü de FastAPI konteynerinde çalışır. |
| [Model yönetimi](backend/src/controllers/model_controller.py) | `ModelCatalog` desteklenen modelleri tanımlar. `ModelDiscovery` kurulumları tarar. `DownloadManager` indirmeyi ilgili sağlayıcıya verir. `ModelManager` seçilen yapılandırmayı hazırlar ve rapor sırasında model geçişini yönetir. |
| [Ollama](backend/src/engines/llm/ollama_engine.py) | Backend, Windows’taki `host.docker.internal:11434` adresine erişir. Canlı çeviriyi TranslateGemma, dört ajanın analizlerini Qwen3 yürütür. [OllamaDownloader](backend/src/runtime/downloads/ollama_downloader.py) aynı sunucunun `/api/pull` yolunu kullanır. |
| [Yerel depolama](docker-compose.yml) | Backend, Windows’taki `./data` klasörünü `/data` olarak görür. SQLite bu dizinde oturumları, transkriptleri, rapor kayıtlarını, ajan çalışmalarını, ayarları ve indirme geçmişini tutar. |

[FastAPI başlangıcı](backend/src/main.py) · [Backend ayarları](backend/src/core/config.py) · [Tarayıcı izinleri](browser_extension/manifest.json)

### Canlı ses akışı

#### Google Meet ve eklenti arasındaki ses yönlendirmesi

| Yön | Yakalanan ses | Çeviriyi kim duyar? |
|---|---|---|
| `outgoing` · kaynak → hedef | Mikrofon | Eklenti sentezlenen sesi `replaceTrack()` ile Meet’in WebRTC mikrofon göndericisine bağlar. Diğer katılımcılar çeviriyi duyar. |
| `incoming` · hedef → kaynak | Meet sekmesi (`tabCapture`) | Çeviriyi eklentinin ayrı ses belgesi üzerinden varsayılan ses çıkışında duyarsın. |

Bu örnekte kaynak dil Türkçe, hedef dil İngilizce. Eklentinin arka plan betiği iki WebSocket bağlantısını yönetir. Mavi ve yeşil bölümler aynı anda çalışabilen iki ses yönünü gösterir.

```mermaid
sequenceDiagram
    participant Meet as Meet sekmesi
    participant Tab as Offscreen belge
    participant Worker as Service worker
    participant Backend as FastAPI
    Worker->>Backend: GET /api/sessions/active
    Backend-->>Worker: Aktif oturum kimliği
    Worker->>Tab: tabCapture kimliğini gönder
    Worker->>Backend: İki WebSocket aç, early_tts=1
    Backend-->>Worker: Her bağlantıda stream_ready
    rect rgba(77, 150, 213, 0.12)
        Note over Meet,Backend: Giden ses · Türkçe → İngilizce
        Meet->>Worker: Mikrofon · PCM16
        Worker->>Backend: outgoing
        Backend-->>Worker: İngilizce WAV parçaları
        Worker-->>Meet: WAV → WebRTC mikrofon izi
    end
    rect rgba(46, 168, 137, 0.12)
        Note over Meet,Backend: Gelen ses · İngilizce → Türkçe
        Meet->>Tab: Sekme sesi
        Tab->>Worker: PCM16
        Worker->>Backend: incoming
        Backend-->>Worker: Türkçe WAV parçaları
        Worker-->>Tab: WAV → yerel ses çıkışı
    end
```

[Meet bağlantısı](browser_extension/meet-hook.js) · [Sekme sesini yakalama](browser_extension/audio/tab-audio.js) · [WebSocket aktarımı](browser_extension/transport/background.mjs)

#### Backend’de bir konuşma parçasının işlenmesi

`ConnectionManager` her `(session_id, direction)` çifti için tek bağlantı kabul eder. `StreamingController` oturumu ve model hazırlığını doğruladıktan sonra her yön için ayrı bir `StreamSession` oluşturur. Aşağıdaki akış eklentinin kullandığı `early_tts=1` modunu gösterir.

```mermaid
flowchart TB
    subgraph ingress["01 · Konuşma algılama ve sıra yönetimi"]
        direction LR
        pcm("AudioReceiver<br/>32 ms PCM16"):::client --> vad["SpeechBuffer<br/>Silero VAD"]
        vad -->|Parça hazır| q[["StreamingQueue<br/>3 bekleyen parça"]]:::core
        q -.->|Dolu| drop["queue_full<br/>Yeni parçayı atla"]:::fail
    end
    ingress -->|WAV| stt["STTStage<br/>Faster Whisper"]:::local
    subgraph early["02 · Early TTS · Çeviri ve seslendirme"]
        direction LR
        llm["TranslateGemma 4B<br/>Metin akışı"]:::model --> buf["SentenceBuffer<br/>Cümle sınırları"]
        buf --> fifo[["Cümle kuyruğu<br/>4 bekleyen cümle"]]:::core
        fifo --> voice["PiperEngine<br/>WAV üretimi"]:::local
    end
    stt -->|Kaynak metin| early
    early -->|Her cümle| wav["StreamProtocol<br/>JSON ve WAV"]:::client
    early -->|Akış tamamlanınca| result["ResultHandler<br/>Oturum zamanları"]
    result -->|Kayıt açıksa| db[("SQLite<br/>transcripts")]:::disk
    result --> done("translation_completed<br/>Metinler ve süreler"):::client
    style ingress fill:transparent,stroke:#7598B4,stroke-dasharray:5 4
    style early fill:transparent,stroke:#9983CD,stroke-dasharray:5 4
    classDef core fill:#114953,stroke:#0E434D,stroke-width:2px,color:#FFFFFF
    classDef client fill:#E5F1FF,stroke:#6495C1,color:#123858
    classDef local fill:#DFF5EE,stroke:#4A9D8D,color:#104B43
    classDef model fill:#EEE9FF,stroke:#9983CD,color:#382768
    classDef disk fill:#FFF1D7,stroke:#D2A258,color:#663B0C
    classDef fail fill:#FFEBE9,stroke:#D47870,color:#842B25
```

`AudioReceiver` 32 ms’lik ses karelerini `SpeechBuffer` üzerinden Silero VAD’a verir. Konuşma bittikçe `StreamingQueue` parçaları geliş sırasına göre işler. Üç parça beklerken yeni bir parça gelirse backend bu parçayı atlar ve istemciye `queue_full` gönderir.

`StreamingTranslationStage` iki görevi birlikte yürütür. İlk görev TranslateGemma’dan gelen metni `SentenceBuffer` ile cümlelere ayırır. İkinci görev sıradaki cümleyi Piper ile seslendirir. Kuyrukta dört cümle birikirse üretici, Piper yer açana kadar yeni cümleyi kuyruğa ekleyemez. Bu sırada ilk cümlenin sesi istemciye ulaşabilir. Standart modda her konuşma parçası için tek WAV üretilir.

`ResultHandler` her ses parçasını `StreamProtocol` üzerinden gönderir. Aynı bağlantıdaki gönderim kilidi, JSON bilgisi ile ona ait WAV arasına başka bir olayın girmesini engeller. Çeviri tamamlandığında kayıt açıksa `TranscriptController` kaynak metni, çeviriyi ve oturuma göre hesaplanan zamanları kaydeder.

[Ses oturumu](backend/src/streaming/stream_session.py) · [Çeviri kuyruğu](backend/src/pipelines/streaming_queue.py) · [Cümle bazlı seslendirme](backend/src/pipelines/stages/streaming_translation_stage.py) · [Sonuçların kaydı](backend/src/streaming/result_handler.py)

### Ollama model geçişleri

Meetlate görüşme sırasında **TranslateGemma 4B**, rapor üretirken **Qwen3 8B** kullanır. Ollama’nın CPU ve GPU kullanımı donanıma ve yapılandırmaya bağlıdır.

Rapor için uygun koşullar oluştuğunda `ReportTaskManager` model geçişini başlatır. `ReportWorkflow` analizleri `AgentOrchestrator` üzerinden yürütür. Qwen3 çağrılarını dört analiz ajanı `OllamaEngine` aracılığıyla yapar.

```mermaid
sequenceDiagram
    participant R as ReportTaskManager
    participant L as report_model_slot
    participant M as ModelManager
    participant W as ReportWorkflow
    participant C as AgentOrchestrator
    participant A as Analiz ajanları
    participant O as Ollama
    R->>L: Rapor için sıra bekle
    L->>L: Bağlantıların kapanmasını bekle
    L->>L: Kilit altında oturumu ve bağlantıları denetle
    L-->>R: Rapor için kilit alındı
    R->>R: Rapor koşullarını doğrula
    rect rgba(50, 166, 149, 0.12)
        R->>M: begin_report
        M->>O: TranslateGemma yüklüyse keep_alive = 0
        M->>O: GET /api/ps ile sonucu doğrula
        O-->>M: TranslateGemma bellekten çıktı
    end
    rect rgba(151, 127, 213, 0.13)
        R->>W: run
        W->>C: Toplantıyı analiz et
        loop Özet, eylemler, kararlar ve konular
            C->>A: İlgili ajanı çalıştır
            A->>O: OllamaEngine ile Qwen3 8B çağrıları
            O-->>A: Yapılandırılmış yanıtlar
            A-->>C: Doğrulanmış sonuç
        end
        C-->>W: Dört analiz tamamlandı
        W->>W: ReportAgent ve ReportPersistence
        W-->>R: Rapor dosyaları hazır
    end
    rect rgba(50, 166, 149, 0.12)
        R->>M: Başarı veya hata sonrası end_report
        M->>O: Qwen3’ü boşalt ve sonucu doğrula
        opt Boşaltma başarılı ve sunucu açık
            M->>M: İki dilde Piper ve Whisper hazırlığı
            M->>O: İki yönde TranslateGemma denemesi
            O-->>M: Çeviri yanıtları
            M-->>R: ready
        end
    end
    R->>L: Kilidi bırak
```

`OllamaEngine` yüklü modeli bellekten çıkarmak için `keep_alive: 0` gönderir ve modelin `/api/ps` listesinden çıkmasını bekler.

1. **Hazırlık.** Açılışta veya **Prepare Models** seçildiğinde `ModelManager` önce Qwen3’ün bellekten çıktığını doğrular. `ModelPreloader` iki dilde Piper ve Whisper’ı, ardından her iki yönde TranslateGemma’yı örnek girdilerle çalıştırır.
2. **Geçiş.** `ReportTaskManager` aktif toplantının bitmesini ve ses bağlantılarının kapanmasını bekler. Rapor koşulları sağlanırsa `ModelManager` TranslateGemma’yı boşaltır. Analiz ajanları Qwen3’ü Ollama üzerinden çağırır.
3. **Görüşmeye dönüş.** Analiz başarılı olsa da hata verse de backend Qwen3’ü boşaltmayı dener. Bu adım başarılıysa ve uygulama kapanmıyorsa çeviri modellerini tekrar hazırlar.

#### Eş zamanlı işlemler ve model kilidi

`model_lifecycle_lock` tek backend sürecinde paylaşılan bir `asyncio.Lock` nesnesidir. Kilidi tutan işlem ve kilidin ne zaman bırakıldığı, yeni bir toplantının ne zaman başlayabileceğini belirler.

| İşlem | Kilit ne zaman kullanılır? | Sistem meşgulse |
|---|---|---|
| [Oturum başlatma](backend/src/controllers/sessions_controller.py) | Başlangıç sırasında aktif oturumu, indirmeleri ve model hazırlığını kontrol eder. | Kilit doluysa veya indirme sürüyorsa `503`, başka bir toplantı açıksa `409` döner. |
| [WebSocket kaydı](backend/src/controllers/streaming_controller.py) | `ConnectionManager` kilit altında oturum ve yön ikilisini kaydeder. Ses işlenirken bağlantı kaydı, çalışan görevler bitene kadar korunur. | Aynı yön için ikinci bağlantı `1008` ile kapanır. |
| [İndirme](backend/src/controllers/model_controller.py) | `ModelController` başlangıç koşullarını kontrol eder. Arka plandaki `DownloadManager`, `model_download_slot` içinde bu kontrolleri yineler ve görev boyunca kilidi tutar. | İlk kontrolde çakışma varsa `409` döner. Görev başlamadan önce toplantı veya bağlantı açılırsa görev `failed` olur. |
| [Model seçimi](backend/src/controllers/settings_controller.py) | `SettingsController` yeni modeli hazırlarken ve ayarları kaydederken kilidi tutar. | Aktif toplantı, ses bağlantısı veya indirme varsa değişiklik reddedilir. |
| [Rapor üretimi](backend/src/runtime/report_task_manager.py) | `report_model_slot` ses bağlantılarının kapanmasını bekler, ardından kilit altında toplantıyı ve bağlantıları tekrar denetler. Kilit analiz, Qwen3’ü boşaltma ve çeviriye dönüş boyunca tutulur. | Görev uygun zamanı bekler. Rapor çalışırken yeni toplantı başlatılamaz. |

[Model yaşam döngüsü](backend/src/runtime/model_lifecycle.py) · [İndirme görevleri](backend/src/runtime/downloads/download_manager.py)

`GET /api/models/status` çeviri yapılandırmasının durumunu, `GET /api/reports/generation-status` ise rapor için bekleyen veya çalışan oturum kimliklerini gösterir.

| Çeviri durumu | Anlamı |
|---|---|
| `idle` | Çeviri etkin değil. Qwen3 rapor üretirken de bu durum görünür. |
| `loading` | Modeller hazırlanıyor. |
| `ready` | Seçili yapılandırma ile çeviri yapılabilir. |
| `unloading` | Ollama modeli bellekten çıkarılıyor. |
| `failed` | Model hazırlığı veya boşaltma işlemi başarısız oldu. |

[ModelManager](backend/src/runtime/model_manager.py) · [ModelPreloader](backend/src/runtime/model_preloader.py) · [Geçiş kilidi](backend/src/runtime/model_lifecycle.py) · [Rapor görevleri](backend/src/runtime/report_task_manager.py)

### Toplantı sonrası çok ajanlı analiz

Rapor için toplantının tamamlanmış, transkript kaydının açık ve en az bir konuşma parçasının kaydedilmiş olması gerekir. Otomatik rapor seçiliyse oturum kapanınca görev oluşturulur. Manuel üretimi **Reports** ekranından başlatabilirsin. Tamamlanmış bir Markdown raporu bulunan oturum için ikinci bir rapor üretilmez.

```mermaid
flowchart TB
    auto("Toplantı sonu<br/>Otomatik rapor"):::client --> run
    manual("Reports ekranı<br/>Manuel istek"):::client --> run
    run["ReportWorkflow<br/>Yeni analiz çalışması"]:::core --> context["TranscriptContextBuilder<br/>Zaman sıralı metin parçaları"]
    subgraph agents["AgentOrchestrator · Qwen3 8B · Sıralı analiz"]
        direction LR
        summary["SummaryAgent<br/>Özet"]:::model --> action["ActionAgent<br/>Yapılacak işler"]:::model
        action --> decision["DecisionAgent<br/>Kararlar"]:::model
        decision --> topic["TopicAgent<br/>Konular"]:::model
    end
    context --> agents
    agents -.->|Adım durumları| runs[("SQLite<br/>agent_runs")]:::disk
    agents --> gate{"Dört ajan da<br/>başarılı mı?"}
    gate -->|Hayır| halt["partial veya failed<br/>Rapor üretimi durur"]:::fail
    gate -->|Evet| merge["ReportAgent<br/>MeetingReport"]:::core
    merge --> save["ReportPersistence<br/>Dosyaları yaz ve doğrula"]
    save --> files["report.md ve report.json"]:::disk
    save --> records[("SQLite · reports<br/>completed veya failed")]:::disk
    style agents fill:transparent,stroke:#9983CD,stroke-dasharray:5 4
    classDef core fill:#114953,stroke:#0E434D,stroke-width:2px,color:#FFFFFF
    classDef client fill:#E5F1FF,stroke:#6495C1,color:#123858
    classDef model fill:#EEE9FF,stroke:#9983CD,color:#382768
    classDef disk fill:#FFF1D7,stroke:#D2A258,color:#663B0C
    classDef fail fill:#FFEBE9,stroke:#D47870,color:#842B25
```

`TranscriptContextBuilder` toplantı verilerini ve transkriptleri araçlar üzerinden alır. Metinleri zaman sırasına göre parçalara ayırır. `AgentOrchestrator` dört analiz ajanını sırayla çalıştırır. Her ajan aynı toplantı bağlamını kullanır. `AgentRunStore` her çalışmanın sonucunu `workflow_id` ile ilişkilendirir. Raporun varsayılan dili oturumun kaynak dilidir.

| Ajan | Rapor akışındaki görevi |
|---|---|
| [SummaryAgent](backend/src/agents/summary_agent.py) | Her transkript parçasını özetler ve parça özetlerini tek toplantı özetinde birleştirir. |
| [ActionAgent](backend/src/agents/action_agent.py) | Üstlenilen işleri, varsa sorumlusunu ve açıkça belirtilen teslim tarihini çıkarır. |
| [DecisionAgent](backend/src/agents/decision_agent.py) | Alınan kararları ve varsa kararın gerekçesini çıkarır. |
| [TopicAgent](backend/src/agents/topic_agent.py) | Görüşülen ana konuları belirler ve tekrar eden konuları birleştirir. |
| [ReportAgent](backend/src/agents/report_agent.py) | Tamamlanan analizlerin oturum ve iş akışı bilgilerini doğrular. Sonuçları ek model çağrısı yapmadan tek bir `MeetingReport` nesnesinde toplar. |

Dört analizden bazıları başarısız olursa `AgentOrchestrator` iş akışını `partial`, tümü başarısız olursa `failed` olarak işaretler. `ReportWorkflow` yalnızca `completed` sonucunda rapor üretir.

`ReportPersistence` iki dosya için önce `processing` kayıtları açar. Dosyaları yazıp doğruladıktan sonra bu kayıtları `completed` olarak günceller. Yazma veya doğrulama hatasında kayıtları `failed` olarak işaretler.

[Rapor iş akışı](backend/src/orchestrator/report_workflow.py) · [Analiz sırası](backend/src/orchestrator/agent_orchestrator.py) · [Rapor kaydı](backend/src/reports/report_persistence.py)

### Veri modeli ve yerel depolama

SQLite’ta her toplantı bir `sessions` satırıdır. Transkriptler, ajan çalışmaları ve raporlar oturuma `session_id` ile bağlanır. `agent_runs.workflow_id` aynı analizdeki dört ajanı rapor diziniyle eşleştirir. `reports.file_path` her çıktı dosyasının konumunu saklar. Şemada bu ilişkileri izlemek için gereken alanlar gösteriliyor.

```mermaid
erDiagram
    direction TB
    sessions ||--o{ transcripts : "konuşma parçaları"
    sessions ||--o{ agent_runs : "analiz adımları"
    sessions ||--o{ reports : "rapor dosyaları"
    sessions {
        int id PK
        text source_language
        text target_language
        int save_transcript
        int generate_report
        text status
    }
    transcripts {
        int id PK
        int session_id FK
        text direction
        text original_text
        text translated_text
        int start_ms
        int end_ms
    }
    agent_runs {
        int id PK
        int session_id FK
        text workflow_id
        text agent_name
        text status
        text result_json
    }
    reports {
        int id PK
        int session_id FK
        text format
        text status
        text file_path
    }
    settings {
        int id PK
        text source_language
        text target_language
        text microphone_device
        text meeting_input_device
        text speaker_device
        text virtual_mic_device
        text llm_model
        text stt_model
        text tts_config_json
        text output_directory
        int save_transcript
        int auto_generate_report
    }
    model_downloads {
        string id PK
        string model_id
        string provider
        string status
        bigint downloaded_bytes
        bigint total_bytes
        datetime started_at
        datetime completed_at
    }
```

**Model indirme geçmişi** oturumlardan bağımsız tutulur. [DownloadHistory](backend/src/runtime/downloads/download_history.py), her deneme için [model_downloads](backend/src/models/model_download.py) tablosuna yeni bir satır ekler. `id` indirme görevini, `model_id` katalogdaki modeli tanımlar. `DownloadManager` açılışta yarım kalan görevleri `interrupted` olarak işaretler ve geçmişi SQLite’tan okur.

**Uygulama ayarları** [settings](backend/src/models/settings.py) tablosunda tek satırda (`id = 1`) tutulur. [SessionController](backend/src/controllers/sessions_controller.py) yeni toplantı açarken istekte belirtilmeyen dil, transkript ve otomatik rapor tercihlerini bu satırdan alır. Her oturum kendi tercihlerini `sessions` tablosunda saklar.

Docker Compose, Windows’taki `./data` dizinini backend içinde `/data` olarak bağlar. Varsayılan kurulumda dosyalar aşağıdaki konumlarda bulunur.

| Yerel yol | İçerik |
|---|---|
| `data/database/localspeak.db` | Ayarlar, oturumlar, transkriptler, raporlar, ajan çalışmaları, indirme geçmişi |
| `data/meetings/{session_id}/reports/{workflow_id}/` | `report.md` ve `report.json` |
| `data/weights/whisper/{model_name}/` | Whisper ağırlıkları |
| `data/weights/tts/` | Piper ONNX ve yapılandırma dosyaları |
| Ollama'nın yerel model deposu | TranslateGemma ve Qwen3 ağırlıkları |

### Teknoloji yığını

| Katman | Teknolojiler |
|---|---|
| Backend | Python, FastAPI, Pydantic, asyncio, REST, WebSocket |
| AI / Audio | Faster Whisper, Silero VAD, TranslateGemma, Qwen3, Piper, Ollama |
| Frontend | React, TypeScript, Vite, TanStack Query, Lucide |
| Browser | Manifest V3, WebRTC, Web Audio API, tabCapture |
| Persistence | SQLite, SQLAlchemy, aiosqlite, Alembic |
| Deployment | Docker Compose, Windows üzerinde yerel Ollama |

### Depo yapısı

```text
MeetLate/
├── backend/
│   ├── src/
│   │   ├── routers/         REST ve WebSocket uç noktaları
│   │   ├── controllers/     Uygulama kuralları
│   │   ├── models/          SQLAlchemy tabloları
│   │   ├── schemas/         Pydantic veri sözleşmeleri
│   │   ├── engines/         VAD, STT, TTS, LLM ve çeviri
│   │   ├── audio/           Konuşma ve cümle tamponları
│   │   ├── pipelines/       Ses çeviri akışları
│   │   ├── streaming/       Canlı ses oturumları
│   │   ├── runtime/         Modeller, bağlantılar ve arka plan işleri
│   │   │   └── downloads/   Sağlayıcılar, görev ve geçmiş
│   │   ├── agents/          Toplantı analiz ajanları
│   │   ├── orchestrator/    Çok ajanlı iş akışları
│   │   ├── tools/           Ajan veri erişim araçları
│   │   └── reports/         Rapor saklama ve çıktı
│   ├── migrations/          Alembic migration'ları
│   └── tests/               Backend testleri
├── frontend/                React web uygulaması
│   └── src/pages/models/    Model yönetim paneli
├── browser_extension/       Google Meet entegrasyonu
├── audio_bridge/            Bağımsız Windows ses test istemcisi
├── docker-compose.yml
└── README.md
```

## API

Base URL: `http://127.0.0.1:8000`. Tam sözleşme için [Swagger](http://127.0.0.1:8000/docs) ve [router kaynakları](backend/src/routers/).

### Model yönetimi API

| Metot | Endpoint | İşlev |
|---|---|---|
| GET | `/api/models/catalog` | Desteklenen model kataloğu |
| GET | `/api/models/inventory` | Kurulum durumu ve seçim bilgisi |
| GET | `/api/models/hardware` | Donanım tespiti |
| GET | `/api/models/status` | Çeviri modellerinin hazırlık durumu |
| POST | `/api/models/preload?force=false` | Model hazırlığı |
| GET | `/api/models/downloads` | İndirme geçmişi |
| GET | `/api/models/downloads/{download_id}` | Tek indirme durumu |
| POST | `/api/models/downloads` | Asenkron indirme başlatma (202) |
| DELETE | `/api/models/downloads/{download_id}` | İptal isteği (202) |
| DELETE | `/api/models/installed/{model_id}` | Kullanılmayan Whisper modelini silme |
| PATCH | `/api/settings` | Model/dil seçimi ve diğer ayar güncellemeleri |

İndirme başlatma ve seçim örnekleri (PowerShell):

```powershell
$base = "http://127.0.0.1:8000/api"
$download = Invoke-RestMethod -Method Post -Uri "$base/models/downloads" -ContentType "application/json" -Body '{"model_id":"whisper-turbo"}'
Invoke-RestMethod "$base/models/downloads/$($download.id)"
# İndirme completed olduktan ve sistem boşta kaldıktan sonra:
Invoke-RestMethod -Method Patch -Uri "$base/settings" -ContentType "application/json" -Body '{"stt_model":"turbo"}'
```

Katalog kimliği `whisper-turbo`, ayarlardaki model adı `turbo` şeklindedir. İndirme örneğini sadece model henüz kurulu değilse çalıştır. Kurulu olmayan modeli seçmek veya çakışan işlem başlatmak reddedilir.

### Oturum, çeviri ve rapor API

| İşlem | Metot ve yol |
|---|---|
| Uygulama ayarları | `GET /api/settings` · `PATCH /api/settings` |
| Oturum başlatma ve kapatma | `POST /api/sessions/start` · `POST /api/sessions/{session_id}/stop` |
| Oturumları okuma | `GET /api/sessions` · `GET /api/sessions/active` · `GET /api/sessions/{session_id}` |
| Transkript | `GET /api/transcripts/session/{session_id}` |
| Metin çevirisi | `POST /api/translation` |
| Multipart ses dosyası çevirisi | `POST /api/pipeline/translate-audio` |
| Canlı ses | `WS /api/streaming/{session_id}/{direction}` |
| Rapor üretimi ve bekleyen işler | `POST /api/reports/session/{session_id}/generate` · `GET /api/reports/generation-status` |
| Rapor işlemleri | `GET /api/reports` · `GET /api/reports/{report_id}/content` · `GET /api/reports/{report_id}/download` · `DELETE /api/reports/{report_id}` |

### WebSocket sözleşmesi

Aynı `session_id` ile her yön için bir bağlantı aç. `outgoing` kaynak dilden hedef dile, `incoming` ters yönde çeviri yapar.

- **Giriş** · `stream_ready` sonrasında sessizlik dahil 16 kHz mono PCM16 LE gönder. Her kare 1.024 bayt (32 ms).
- **Çıkış** · `?early_tts=1` ile her `translation_audio_chunk` mesajını bir WAV izler. Parçaları sırayla oynat. `translation_completed` son metni bildirir.
- **Durdurma** · WebSocket’e `stop` göndererek ilgili akışı, `POST /api/sessions/{session_id}/stop` ile toplantıyı kapat.

[WebSocket protokolü ve oynatma sırası](browser_extension/README.md#websocket-protokolü) · [Sunucu kodu](backend/src/streaming/stream_session.py)

## Testler

Repo kökünde çalıştır. Backend birim testleri için Docker’daki `backend` servisi açık olmalı.

```powershell
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
node --test "browser_extension/tests/*.test.*"
docker compose exec -T backend python -m unittest discover -v -s tests
```

**Canlı bağlantı testi** için modeller `ready` olduğunda ayrı bir test oturumu aç. Aşağıdaki komuta bu oturumun kimliğini gir.

```powershell
$testSessionId = Read-Host "Test oturumu kimliği"
docker compose exec backend python -m tests.test_bidirectional_websocket $testSessionId
```

[Diğer backend testleri](backend/tests/) · [İki katılımcılı Meet testi](browser_extension/README.md#iki-katılımcıyla-canlı-test) · [Windows Audio Bridge](audio_bridge/)

## Sorun giderme

| Belirti | Kontrol |
|---|---|
| Model durumu `failed` | Backend loglarını, `data/weights` yollarını ve Ollama bağlantısını kontrol et. `ollama ps` ile çalışan modelleri gör. Sorunu giderdikten sonra toplantı yokken manuel preload ile yeniden dene. |
| Backend Ollama’ya erişemiyor | Windows’ta `/api/tags` uç noktasının yanıt verdiğini ve erişilebilir olduğunu kontrol et. Modeller henüz kurulu değilse Models ekranından indir. Container bağlantısını aşağıdaki komutla sına. |
| Oturum başlatırken `409` | `/api/sessions/active` üzerinden mevcut oturumu kontrol et. Test için yalnızca kendi oturumunu kapat. |
| Oturum başlatırken `503` | `/api/models/status` ve `/api/reports/generation-status` üzerinden model hazırlığını veya rapor işini kontrol et. TranslateGemma yeniden `ready` olduğunda tekrar dene. |
| Meet paneli gelen sesi açamıyor | Meet sekmesindeyken paneli tarayıcının Meetlate simgesinden yeniden aç. Web arayüzünde aktif oturum olduğundan emin ol. |
| Rapor görünmüyor | Oturum tamamlanmış ve kayıtlı transkript içermeli. Bekleyen işler için `/api/reports/generation-status`, hatalar için backend logları kullanılabilir. |
| Models ekranında `incomplete` | Otomatik onarım yok. Kullanılmayan Whisper modeli silinip tekrar indirilebilir. Seçili veya zorunlu model için dosya yollarını kontrol et; çalışan görevleri durdurmadan dosya silme. |
| GPU `unknown` | Backend container içinde `nvidia-smi` bulunmayabilir. Windows terminalinde `ollama ps` ve `nvidia-smi` ile Ollama kullanımını ayrıca kontrol et. |
| Model işlemi `409` | Aktif toplantı, açık ses bağlantıları, indirme veya rapor/preload işlemi olup olmadığını kontrol et. İşlem bittikten sonra yeniden dene. |
| Migration sürümü belirsiz | `docker compose exec backend alembic current` ve `docker compose exec backend alembic heads` çıktılarını karşılaştır. |

```powershell
docker compose exec backend python -c "import os, urllib.request; url = os.environ['OLLAMA_BASE_URL'].rstrip('/') + '/api/tags'; print(urllib.request.urlopen(url, timeout=10).status)"
```

## Gizlilik ve kapsam

- Transkript ve otomatik rapor tercihleri varsayılan olarak kapalıdır. Canlı ses çevirisi ham PCM ve WAV’ı kalıcı olarak yazmaz. Kayıt etkinleştirildiğinde transkriptler ve raporlar kişisel veri içerebilir. `.env`, veritabanı, ağırlıklar ve toplantı çıktıları Git dışında tutulur.
- Google Meet’in normal medya trafiği toplantı platformu üzerinden devam eder. Meetlate’in konuşma algılama, çeviri, ses üretimi ve rapor analizi yerelde çalışır.
- Mevcut kurulum tek bilgisayarda, tek aktif oturum ve tek backend worker ile çalışacak şekilde tasarlanmıştır. Portlar host’ta `127.0.0.1` adresine bağlıdır. Ağ üzerinden dağıtım için REST ve WebSocket oturum yetkilendirmesi ile Origin doğrulaması gereklidir.
- Rapor görev kuyruğu bellektedir. Backend yeniden başlarsa bekleyen işler otomatik geri yüklenmez. Tamamlanmış raporlar ve SQLite kayıtları yerel diskte kalır.
- Tarayıcı eklentisi Google Meet sekmelerinde çalışır.
- Model indirmeleri internet erişimi gerektirir. Yerel inference ile model indirme ve Google Meet'in normal ağ trafiği birbirinden farklıdır. İndirme geçmişi SQLite üzerinde saklanır; rapor görevlerinin aksine indirme durumları yeniden açılışta geçmişten okunabilir.
