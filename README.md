<img src="frontend/src/assets/logo-meet.png" alt="Meetlate logosu" width="72">

# Meetlate

**Google Meet toplantıları için yerel ses çevirisi ve toplantı raporlama.**

## Proje hakkında

Meetlate, aynı toplantıda farklı dillerde konuşan kişilerin görüşmeye kendi dillerinde katılabilmesi için geliştirilen Windows odaklı bir proje. İlk kullanım senaryosu **Google Meet’te Türkçe ↔ İngilizce görüşmeler**. Örneğin sen Türkçe konuştuğunda karşı taraf İngilizce çeviriyi Meet içinde duyar. O İngilizce yanıt verdiğinde Türkçe çeviri senin kulaklığında veya hoparlöründe çalar.

- **Görüşme sırasında** tarayıcı eklentisi mikrofon ve Meet sekmesinin sesini işler. TranslateGemma 4B Türkçe ve İngilizce metinleri iki yönde çevirir. Web arayüzünden çeviri yönünü ve kayıt tercihini seçebilir, oturumu başlatıp bitirebilirsin.
- **Görüşme sonrasında** kayıt açıksa orijinal konuşmayı ve çevirisini birlikte inceleyebilirsin. Meetlate, TranslateGemma’yı GPU belleğinden boşaltır. Qwen3 8B modelini kullanan dört uzman yapay zekâ ajanı toplantının özetini, kararlarını, aksiyonlarını ve konuşulan konularını çıkarır. ReportAgent bu çıktıları bir araya getirerek ilgili transkript segmentlerinin referanslarını içeren, Markdown olarak indirilebilir bir rapor oluşturur. Rapor işlemi tamamlandığında çeviri modeli tekrar hazırlanır.
- **Yerel işlem** sayesinde konuşma algılama, çeviri ve rapor analizi bilgisayarında çalışır. Transkript kaydı varsayılan olarak kapalıdır. Kaydetmeyi seçtiğinde metinler ve rapor çıktıları yerel diskte tutulur.

> **Geliştirme durumu.** Meetlate yerel bir MVP. Eklentinin `0.3.x` sürümlerinde giden çeviri gerçek bir Meet görüşmesinde denendi. Güncel `0.4.0` için [iki yönlü görüşme testi](browser_extension/README.md) ayrı bir doğrulama adımıdır.

[Windows kurulumu](#geliştirme-ortamını-kurma-windows) · [İlk görüşme](#google-meet-ile-ilk-görüşme) · [Mimari](#mimari) · [GPU model yaşam döngüsü](#gpu-model-yaşam-döngüsü) · [API](#api) · [Testler](#testler)

## Geliştirme ortamını kurma (Windows)

Gereksinimler Git ve depo erişimi, Docker Desktop (Linux container), [Windows için Ollama](https://ollama.com/download/windows) ve model ağırlıkları için disk alanı. Eklenti için Chrome veya Edge kullanılır. Manifest, minimum Chrome sürümünü `116` olarak bildirir. Node.js 24, frontend ve eklenti kontrollerini Windows üzerinde çalıştırmak için kullanılır. Windows Audio Bridge için ayrıca Python 3.11 veya 3.12 gerekir.

### 1. Depoyu klonla

```powershell
git clone https://github.com/talhayilldizz/meet-translate-local.git
Set-Location meet-translate-local
```

### 2. Ollama, TranslateGemma ve Qwen’i hazırla

Ollama’yı kur. Yerel çalışma için `OLLAMA_NO_CLOUD` değerini sunucuyu başlatacağın terminalde ayarla. Aşağıdaki yöntemi kullanacaksan önce görev çubuğundan çalışan Ollama uygulamasını kapat ve sunucu terminalini açık bırak.

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Ayrı bir PowerShell terminalinde iki modeli indir ve yerel API’de göründüklerini kontrol et.

```powershell
ollama pull translategemma:4b
ollama pull qwen3:8b
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

Model ve kurulum ayrıntıları için [TranslateGemma 4B](https://ollama.com/library/translategemma:4b), [Qwen3 8B](https://ollama.com/library/qwen3:8b) ve [Ollama Windows dokümantasyonu](https://docs.ollama.com/windows).

### 3. Ortam değişkenlerini ayarla

Repo kökünde `.env` dosyasını aşağıdaki içerikle oluştur. Compose, host’taki `./data` klasörünü backend container’ında `/data` olarak bağlar. Backend Windows’taki Ollama’ya `host.docker.internal` üzerinden erişir. [Compose yapılandırması](docker-compose.yml) · [Backend ayarları](backend/src/core/config.py)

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

### 4. Whisper ve Piper ağırlıklarını indir

Repo kökünde aşağıdaki PowerShell komutlarını çalıştır. Faster Whisper için çok dilli `medium` modeli, Piper için Türkçe DFKI ve İngilizce Lessac sesleri kullanılır.

```powershell
New-Item -ItemType Directory -Force data/weights/whisper/medium, data/weights/tts, data/database, data/meetings | Out-Null

$whisperUrl = "https://huggingface.co/Systran/faster-whisper-medium/resolve/main"
foreach ($name in @("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")) {
    curl.exe -fL "$whisperUrl/$name" -o "data/weights/whisper/medium/$name"
    if ($LASTEXITCODE -ne 0) { throw "Whisper dosyası indirilemedi: $name" }
}

$piperUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
$voices = @{
    "tr_TR-dfki-medium" = "tr/tr_TR/dfki/medium"
    "en_US-lessac-medium" = "en/en_US/lessac/medium"
}
foreach ($voice in $voices.Keys) {
    foreach ($extension in @("onnx", "onnx.json")) {
        curl.exe -fL "$piperUrl/$($voices[$voice])/$voice.$extension" -o "data/weights/tts/$voice.$extension"
        if ($LASTEXITCODE -ne 0) { throw "Piper dosyası indirilemedi: $voice.$extension" }
    }
}
```

Model kaynakları ve lisansları için [Faster Whisper Medium](https://huggingface.co/Systran/faster-whisper-medium) ve [Piper Voices](https://huggingface.co/rhasspy/piper-voices).

### 5. Veritabanını hazırla ve uygulamayı başlat

```powershell
docker compose build backend frontend
docker compose run --rm backend alembic upgrade head
docker compose up -d backend frontend
```

Backend açılırken önceki çalışmadan kalan Qwen3 8B modelini boşaltır, yapılandırılan Whisper modelini ve Piper’ı CPU’da hazırlar ve TranslateGemma 4B ile iki yönde çeviri warm-up’ı yapar. Yeni veritabanında `stt_model` alanı `small` olarak gelebilir. Backend erişilebilir olduğunda ve aktif toplantı yokken aşağıdaki komutlarla Whisper Medium seçimini kaydet ve model hazırlığını tamamla.

```powershell
$settings = Invoke-RestMethod http://127.0.0.1:8000/api/settings
if ($settings.stt_model -ne "medium") {
    Invoke-RestMethod -Method Patch -Uri "http://127.0.0.1:8000/api/settings" -ContentType "application/json" -Body '{"stt_model":"medium"}'
}
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/models/preload"
Invoke-RestMethod http://127.0.0.1:8000/api/models/status
ollama ps
```

`status` alanı `ready`, `configuration.stt_model` alanı `medium` olduğunda görüşme başlatabilirsin. Hazırlığı izlemek için `docker compose logs -f backend` komutunu kullan. Mevcut bir veritabanına migration uygulamadan önce yedek al.

| Adres | Kullanım |
|---|---|
| [127.0.0.1:5173](http://127.0.0.1:5173/) | Meetlate web arayüzü |
| [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | REST API ve Swagger |
| [127.0.0.1:8000/health](http://127.0.0.1:8000/health) | Backend ve veritabanı bağlantısı |
| [127.0.0.1:8000/api/models/status](http://127.0.0.1:8000/api/models/status) | Model hazırlık durumu |

### 6. Tarayıcı eklentisini yükle

Chrome’da `chrome://extensions`, Edge’de `edge://extensions` sayfasını aç. **Geliştirici modu → Paketlenmemiş öğe yükle** ile [browser_extension](browser_extension/) klasörünü seç. Açık Meet sekmesini yenile. [Eklenti kurulumu ve doğrulama](browser_extension/README.md)

## Google Meet ile ilk görüşme

1. **Overview** sayfasında dil yönünü seç. Rapor istiyorsan **Save transcript locally** seçeneğini aç. Otomatik rapor için **Settings** sayfasındaki **Automatic meeting reports** ayarını oturumu başlatmadan önce etkinleştir.
2. **Start meeting** ile Meetlate oturumunu aç. Google Meet görüşmesine katıl. Tarayıcı araç çubuğundaki Meetlate simgesinden **Meet panelini aç**, ardından panelde **Çeviriyi başlat** düğmesine bas.
3. **İki yönlü çeviri açık** durumunu bekle. Türkçe → İngilizce ayarında sen Türkçe konuşup kısa bir ara verdiğinde karşı taraf İngilizce çeviriyi duymalı. Karşı taraf İngilizce konuştuğunda cihazında Türkçe çeviri çalmalı.
4. **Çeviriyi durdur** ile eklentinin ses bağlantılarını kapat. Fiziksel mikrofona dönmek için panelde beliren **Toplantı mikrofonuna dön** seçeneğini kullan. Meetlate oturumunu tamamlamak için web arayüzünde **End meeting** düğmesine bas.
5. Kayıtlı metinleri **Transcripts** ekranında aç. **Reports** ekranında otomatik raporu bekle veya **Generate Report** ile manuel üretim başlat. Rapor için tamamlanmış bir oturum ve en az bir kayıtlı transkript segmenti gerekir. Qwen3 ile rapor üretilirken yeni toplantı başlatılamaz. TranslateGemma tekrar `ready` olduğunda yeni görüşmeye geçebilirsin.

Görüşmeden önce katılımcıları çeviri ve varsa kayıt hakkında bilgilendir. Yerel oynatma Windows’un varsayılan ses çıkışını kullanır. [İki katılımcılı canlı test](browser_extension/README.md)

## Mimari

**React arayüzü oturumu**, **Manifest V3 eklentisi toplantı sesini**, **FastAPI backend ise çeviri, kayıt ve raporları** yönetir. Vite, arayüzün `/api` isteklerini Docker ağındaki backend’e iletir. Eklenti yerel backend’e doğrudan bağlanır. `session_id` aynı toplantının arayüzünü, iki ses yönünü ve kayıtlarını birbirine bağlar.

```mermaid
flowchart LR
    UI["React arayüzü"]
    MEET["Google Meet"]
    EXT["MV3 eklentisi"]
    BRIDGE["Windows Audio Bridge"]

    subgraph BACKEND["FastAPI · Docker"]
        direction TB
        API["REST ve WebSocket"]
        LIVE["Speech-to-speech ve streaming pipeline"]
        CPU["CPU<br/>Silero VAD · Faster Whisper medium · Piper"]
        TRANSLATE["TranslationEngine<br/>TranslateGemmaEngine"]
        REPORT["ReportWorkflow<br/>Qwen ajanları"]
        LIFECYCLE["ModelManager · ReportTaskManager<br/>model_lifecycle_lock"]
        API --> LIVE
        LIVE <--> CPU
        LIVE <--> TRANSLATE
        API -->|"Oturum · preload · rapor"| LIFECYCLE
        LIFECYCLE -->|"Model geçişinden sonra"| REPORT
    end

    subgraph OLLAMA["Windows · Ollama · GPU (dönüşümlü)"]
        direction TB
        GEMMA["translategemma:4b<br/>Toplantı çevirisi"]
        QWEN["qwen3:8b<br/>Ajan analizi"]
    end

    DB[("SQLite")]
    FILES["JSON ve Markdown"]

    UI -->|"REST · Vite proxy"| API
    MEET <-->|"WebRTC ve sekme sesi"| EXT
    EXT <-->|"REST ve iki WebSocket"| API
    BRIDGE <-->|"Ses testi · WebSocket"| API
    API <--> DB
    API -->|"Rapor içeriğini oku"| FILES
    TRANSLATE <-->|"TR ↔ EN metin çevirisi"| GEMMA
    LIFECYCLE -.->|"Preload ve unload"| GEMMA
    LIFECYCLE -.->|"Unload"| QWEN
    LIVE -->|"Kayıt açıksa transkript"| DB
    REPORT <-->|"Pydantic şemalarına göre analiz"| QWEN
    REPORT <--> DB
    REPORT --> FILES

    classDef translation fill:#E8F5EE,stroke:#478368,color:#164734
    classDef agent fill:#EAF3FC,stroke:#5C83A9,color:#193652
    class GEMMA,TRANSLATE translation
    class QWEN,REPORT agent
```

Ollama’da çeviri ve ajan modelleri aynı GPU belleğini sırayla kullanır. TranslateGemma normal çeviri yolunda çalışır, Qwen rapor üretimi için yüklenir.

| Model | Çalışma ortamı | Görevi |
|---|---|---|
| Silero VAD | CPU · Backend | Konuşma başlangıcı ve bitişini belirleme |
| Faster Whisper `medium` | CPU · Backend | Konuşmayı kaynak dilde metne dönüştürme (STT) |
| TranslateGemma `translategemma:4b` | GPU · Ollama | TR ↔ EN metin çevirisi (normal ve streaming) |
| Piper (DFKI / Lessac) | CPU · Backend | Hedef dilde konuşma sentezleme (TTS) |
| Qwen3 `qwen3:8b` | GPU · Ollama | Toplantı sonrası çok ajanlı analiz |

### Canlı ses akışı

| Yön | Ses kaynağı | Çeviri sesi |
|---|---|---|
| `outgoing` | Meet’in fiziksel mikrofon izi | `replaceTrack()` ile Meet’in WebRTC mikrofon göndericisine bağlanan sentetik iz |
| `incoming` | Kullanıcının seçtiği Meet sekmesi, `tabCapture` ile | Offscreen belgeden Windows’un varsayılan hoparlör veya kulaklık çıkışı |

```mermaid
sequenceDiagram
    participant UI as Web arayüzü
    participant EXT as Meet eklentisi
    participant API as FastAPI
    participant PIPE as StreamingPipeline ve FIFO
    participant GEMMA as Ollama / TranslateGemma 4B

    UI->>API: POST /api/sessions/start
    API-->>UI: Aktif oturum ve session_id
    EXT->>API: GET /api/sessions/active
    API-->>EXT: Aynı session_id
    EXT->>API: outgoing ve incoming WebSocket bağlantıları (?early_tts=1)
    API->>API: Aktif oturum, model readiness ve bağlantı kontrolü
    API-->>EXT: Her bağlantıya stream_ready
    loop Her yön kendi kuyruğunda
        EXT->>API: PCM16 kareleri ve sessizlik
        API->>PIPE: Silero VAD ile konuşma segmentini algıla
        PIPE->>PIPE: Segmenti FIFO kuyruğundan al, Faster Whisper Medium ile STT
        alt Early TTS
            PIPE->>GEMMA: Kaynak metin ve hedef dil (streaming)
            loop Çeviri metni geldikçe
                GEMMA-->>PIPE: Metin parçaları
                opt SentenceBuffer seslendirilecek cümle oluşturduğunda
                    PIPE->>PIPE: Piper ile cümleyi seslendir
                    PIPE-->>API: Cümle WAV parçası
                    API-->>EXT: translation_audio_chunk JSON
                    API-->>EXT: İlişkili binary WAV
                end
            end
        else Normal çeviri
            PIPE->>GEMMA: Kaynak metin ve hedef dil
            GEMMA-->>PIPE: Çeviri metninin tamamı
            PIPE->>PIPE: Piper ile tek WAV oluştur
        end
        PIPE-->>API: Metinler ve süreler
        opt Transkript kaydı açık
            API->>API: Oturum ve izin kontrolü, SQLite kaydı
        end
        API-->>EXT: translation_completed JSON
        opt Normal çeviri modu
            API-->>EXT: Varsa ilişkili binary WAV
        end
    end
    UI->>API: POST /api/sessions/{id}/stop
    API-->>EXT: stream_end / meeting_ended
    API->>API: Worker ve devam eden inference işlemlerini bekle
    Note over API,GEMMA: Bağlantılar tamamen sonlanana kadar model geçişi engellenir
```

- Her yönde bağımsız konuşma algılama durumu, üç bekleyen segment kapasiteli FIFO kuyruk ve oynatma hattı bulunur. Backend’de `queue_full` bir konuşma segmentinin kuyruğa alınamadığını bildirir. Eklentinin oynatma kuyruğu da kapasitesine ulaştığında atlanan çeviriyi panelde gösterir.
- Normal ses çevirisinde `SpeechToSpeechPipeline`, Faster Whisper Medium ile metni çıkarır, `TranslationEngine` üzerinden TranslateGemma’yı çağırır ve Piper ile tek WAV üretir. REST ses dosyası çevirisi de bu hattı kullanır. Bağımsız REST metin çevirileri doğrudan `TranslationEngine` üzerinden aynı modeli kullanır.
- Early TTS modunda `StreamingTranslationStage`, TranslateGemma’dan gelen metin akışını `SentenceBuffer` ile cümlelere ayırır. Piper, hazır cümleleri sırayla seslendirirken TranslateGemma sonraki metin parçalarını üretmeye devam edebilir. Metin akışı bittiğinde tamponda kalan metin de seslendirilir.
- Gelen çeviri, yakalanan Meet sekmesinin dışındaki offscreen ses bağlamında oynatılır. Giden çeviriyi durdurduktan sonra fiziksel mikrofona dönüş panelden açık bir kullanıcı eylemi gerektirir.

[Ses oturumu](backend/src/streaming/stream_session.py) · [Çeviri hattı](backend/src/pipelines/speech_to_speech_pipeline.py) · [Streaming çeviri](backend/src/pipelines/stages/streaming_translation_stage.py) · [TranslateGemma engine](backend/src/engines/translation/translategemma_engine.py) · [Eklenti ses katmanı](browser_extension/README.md#ses-ve-oturum)

### GPU model yaşam döngüsü

Meetlate, model hazırlığını `ModelManager` ile, rapor zamanlamasını `ReportTaskManager` ile yürütür. Aşağıdaki akış normal açılışı ve çeviri–rapor geçişini gösterir. İki Ollama modeli aynı anda GPU’ya yüklenmez. Model değişmeden önce boşaltmanın tamamlandığı doğrulanır.

```mermaid
flowchart TD
    START["Backend açılışı / manuel preload"] --> GUARD{"Aktif toplantı veya açık<br/>WebSocket bağlantısı var mı?"}
    GUARD -->|"Evet"| BLOCKED["Yeni model hazırlığı engellenir"]
    GUARD -->|"Hayır"| UNLOAD_Q["loading<br/>Kalan Qwen3 8B modelini boşalt"]
    UNLOAD_Q -->|"Boşaltma doğrulandı"| PRELOAD["loading<br/>Whisper Medium ve Piper warm-up<br/>TranslateGemma 4B preload · TR ↔ EN"]
    PRELOAD -->|"Hazırlık başarılı"| READY["ready<br/>TranslateGemma 4B"]
    READY -->|"Toplantı başlangıcı"| MEETING["Aktif toplantı<br/>TranslateGemma ile iki yönlü çeviri"]
    MEETING -->|"Toplantı sonu"| READY
    READY -->|"Rapor isteği"| WAIT["Aktif toplantının bitmesini ve<br/>WebSocket worker'larının sonlanmasını bekle"]
    MEETING -->|"Rapor planlandı"| WAIT
    WAIT --> ELIGIBLE{"Rapor üretmeye uygun mu?"}
    ELIGIBLE -->|"Hayır"| READY
    ELIGIBLE -->|"Evet"| UNLOAD_G["unloading<br/>TranslateGemma 4B modelini boşalt"]
    UNLOAD_G -->|"Boşaltma doğrulandı"| AGENTS["idle<br/>Qwen3 8B ile çok ajanlı rapor"]
    AGENTS -->|"Başarı veya hata"| CLEANUP["unloading<br/>Qwen3 8B modelini boşalt"]
    CLEANUP -->|"Boşaltma doğrulandı"| CLOSING{"Backend kapanıyor mu?"}
    CLOSING -->|"Hayır"| PRELOAD
    CLOSING -->|"Evet"| STOPPED["idle<br/>Model yeniden yüklenmez"]
    READY -->|"Backend kapanıyor"| SHUTDOWN["unloading<br/>TranslateGemma 4B modelini boşalt"]
    SHUTDOWN -->|"Boşaltma doğrulandı"| STOPPED
    UNLOAD_Q -->|"Hata"| FAILED["failed<br/>Çeviri hazır değil"]
    PRELOAD -->|"Hata"| FAILED
    UNLOAD_G -->|"Hata"| FAILED
    CLEANUP -->|"Hata"| FAILED
    SHUTDOWN -->|"Hata"| FAILED
    FAILED -->|"Sorun giderildi, manuel preload"| START

    classDef translation fill:#E8F5EE,stroke:#478368,color:#164734
    classDef agent fill:#EAF3FC,stroke:#5C83A9,color:#193652
    classDef error fill:#FCE9E7,stroke:#B75D55,color:#702B25
    class PRELOAD,READY,MEETING translation
    class AGENTS agent
    class FAILED error
```

- **Açılış ve çeviri.** Backend, önceki çalışmadan kalan `qwen3:8b` varsa boşaltır. Whisper Medium ve Piper’ı CPU’da, `translategemma:4b` modelini Ollama’da iki yön için hazırlar. `settings.stt_model` için `medium` kullanılır. `settings.llm_model` çeviri modelidir. Açılışta bu alandaki eski `qwen3:8b` varsayılanı `translategemma:4b` olarak güncellenir. Diğer ayarlar korunur. Ajanlar modeli [AgentConfig](backend/src/agents/agent_config.py) üzerinden seçer.
- **Rapor.** Otomatik ve manuel işler aktif toplantının bitmesini ve her iki yöndeki WebSocket görevlerinin sonlanmasını bekler. İptal durumunda devam eden inference tamamlanana kadar bağlantı kaydı korunur. Uygunluk kontrolünden sonra TranslateGemma boşaltılır. Ajanlar ilk çağrıda `qwen3:8b` yükler. Rapor başarılı olsa da hata verse de Qwen boşaltılır. Uygulama kapanmıyorsa çeviri tekrar hazırlanır.
- **Eş zamanlılık.** Tek backend sürecinde `model_lifecycle_lock` raporu, oturum başlangıcını, WebSocket kaydını, manuel hazırlığı ve REST çevirilerini koordine eder. Canlı sesin iki yönü paralel çalışır. Geçiş sırasında oturum başlangıcı `503` dönebilir. Aktif toplantı veya kapanan bağlantı varken zorunlu preload ve model değişikliği `409` döner. Hazır ayarlarla normal preload önbellekten yanıt verebilir.
- **Doğrulama.** Backend, [Ollama boşaltma isteğinden](https://docs.ollama.com/faq) sonra modelin [çalışan modeller listesinden](https://docs.ollama.com/api/ps) çıktığını doğrular. Boşaltma veya hazırlık başarısızsa durum `failed` olur. Sorunu giderdikten sonra toplantı yokken `POST /api/models/preload?force=true` ile yeniden dene. `ollama ps` ile yüklenen modeli kontrol edebilirsin. Aynı Ollama sunucusuna dışarıdan yapılan çağrılar bu kilide katılmaz.

| `GET /api/models/status` | Çeviri ve toplantı durumu |
|---|---|
| `loading` | Model hazırlığı sürüyor. |
| `ready` | Çeviri yapılandırması hazır. Yeni oturum için aktif toplantı ve kilit de kontrol edilir. |
| `unloading` | Modelin bellekten çıkarılması bekleniyor. |
| `idle` | Çeviri modeli hazır değil. Qwen ile rapor çalışırken de bu durum döner. |
| `failed` | Model hazırlığı veya boşaltma işlemi başarısız oldu. |

Bu sürümde çeviri için yalnızca `translategemma:4b` desteklenir. Eski bir özel model ayarı korunmuşsa toplantı yokken `PATCH /api/settings` ile `{"llm_model":"translategemma:4b"}` gönderip preload işlemini tekrarla. Backend yeniden başladığında SQLite’ta aktif oturum varsa otomatik hazırlık da engellenir. Oturumu kontrol et ve tamamlandıktan sonra manuel hazırlığı çalıştır. Çeviri hazır olana kadar REST çeviri istekleri `503` dönebilir.

[Model yönetimi](backend/src/runtime/model_manager.py) · [Model yaşam döngüsü kilidi](backend/src/runtime/model_lifecycle.py) · [Model preloader](backend/src/runtime/model_preloader.py) · [Bağlantı yönetimi](backend/src/runtime/connection_manager.py)

### Toplantı sonrası rapor

Akış iki yerden başlar: **End meeting** sonrasında otomatik olarak veya **Reports → Generate Report** ile manuel olarak. Ajanların kullandığı transkriptler, çalışma kayıtları ve rapor dosyaları şemada ayrı ayrı gösterilir.

```mermaid
flowchart TD
    subgraph REQUEST["Rapor isteği ve zamanlama"]
        STOP["End meeting<br/>Oturum tamamlandı"] --> AUTO{"Otomatik rapor ve kayıt açık mı?"}
        AUTO -->|"Hayır"| SKIP["Otomatik iş planlanmaz"]
        AUTO -->|"Evet"| QUEUE["ReportTaskManager<br/>Aktif toplantının ve tüm ses görevlerinin bitmesini bekler"]
        MANUAL["Reports · Generate Report"] --> CONTROLLER["ReportController<br/>Manuel isteği doğrular"] --> QUEUE
        QUEUE --> ELIGIBLE{"Üretim için uygun mu?"}
        ELIGIBLE -->|"Hayır"| REJECT["İş atlanır"]
    end

    subgraph SWITCH["GPU model geçişi · başlangıç"]
        RELEASE_GEMMA["ModelManager<br/>TranslateGemma 4B unload"]
        CHECK_GEMMA{"Ollama /api/ps<br/>TranslateGemma bellekten çıktı mı?"}
        RELEASE_GEMMA --> CHECK_GEMMA
        CHECK_GEMMA -->|"Hayır / hata"| MODEL_FAILED["Model durumu failed"]
    end

    subgraph INPUT["Transkript bağlamı"]
        WORKFLOW["ReportWorkflow"] --> ORCH["AgentOrchestrator"]
        ORCH --> BUILDER["TranscriptContextBuilder<br/>Sayfalama, sıralama ve parçalara ayırma"]
        BUILDER --> CONTEXT["MeetingContext<br/>Parçalar ve transkript kimlikleri"]
        BUILDER -.->|"Okuma araçları"| TOOLS["GetMeetingTool<br/>GetTranscriptsTool"]
        TOOLS -.-> SOURCE[("SQLite<br/>sessions ve transcripts")]
    end

    subgraph ANALYSIS["Çok ajanlı analiz · sıralı"]
        direction LR
        SUMMARY["SummaryAgent<br/>Özet"] --> ACTION["ActionAgent<br/>Aksiyonlar"]
        ACTION --> DECISION["DecisionAgent<br/>Kararlar"] --> TOPIC["TopicAgent<br/>Konular"]
    end

    LLM["Yerel Ollama · qwen3:8b<br/>İlk ajan çağrısında yüklenir"]
    RUNS[("SQLite · agent_runs<br/>Adım durumu ve sonuçları")]
    VALIDATE{"Dört analiz adımı tamamlandı mı?"}
    FAILED["Workflow failed / partial<br/>Rapor dosyaları oluşturulmaz"]

    subgraph OUTPUT["Raporu kaydet ve göster"]
        BUILD["ReportAgent<br/>Sonuçları MeetingReport olarak birleştirir"]
        SAVE["ReportPersistence<br/>ReportStore: processing"]
        EXPORT["ExportReportTool<br/>ReportRenderer ile dosyaları yazar"]
        COMPLETE["Dosyaları doğrula<br/>ReportStore: completed"]
        JSON["report.json"]
        MD["report.md"]
        REPORTS[("SQLite · reports<br/>Durum ve dosya yolları")]
        API["Reports API<br/>Tamamlanan Markdown raporları"]
        VIEW["React · Reports<br/>Önizleme ve indirme"]

        BUILD --> SAVE --> EXPORT --> COMPLETE
        EXPORT --> JSON
        EXPORT --> MD
        COMPLETE --> REPORTS --> API --> VIEW
        MD -.->|"Dosya içeriği"| API
    end

    subgraph RESTORE["GPU model geçişi · rapor sonu"]
        RELEASE_QWEN["ReportTaskManager · finally<br/>ModelManager ile Qwen3 8B unload"]
        CHECK_QWEN{"Qwen bellekten çıktı mı?"}
        SHUTTING_DOWN{"Backend kapanıyor mu?"}
        RELOAD_GEMMA["ModelPreloader<br/>TranslateGemma 4B preload ve warm-up"]
        READY["Çeviri ready"]
        STOPPED["Model yeniden yüklenmez"]
        RELEASE_QWEN --> CHECK_QWEN
        CHECK_QWEN -->|"Evet"| SHUTTING_DOWN
        SHUTTING_DOWN -->|"Hayır"| RELOAD_GEMMA
        SHUTTING_DOWN -->|"Evet"| STOPPED
        RELOAD_GEMMA -->|"Başarılı"| READY
    end

    ELIGIBLE -->|"Evet"| RELEASE_GEMMA
    CHECK_GEMMA -->|"Evet"| WORKFLOW
    CONTEXT --> ANALYSIS
    ANALYSIS -.->|"Yapılandırılmış model çağrıları"| LLM
    ANALYSIS -.->|"Her ajan çalışması"| RUNS
    ANALYSIS --> VALIDATE
    VALIDATE -->|"Hayır"| FAILED
    VALIDATE -->|"Evet"| BUILD
    COMPLETE --> RELEASE_QWEN
    FAILED --> RELEASE_QWEN
    WORKFLOW -.->|"İş akışının herhangi bir aşamasında hata"| RELEASE_QWEN
    CHECK_QWEN -->|"Hayır / hata"| MODEL_FAILED
    RELOAD_GEMMA -->|"Hata"| MODEL_FAILED

    classDef component fill:#EAF3FC,stroke:#5C83A9,color:#193652
    classDef agent fill:#E8F5EE,stroke:#478368,color:#164734
    classDef data fill:#F1F3F6,stroke:#708092,color:#25374A
    classDef translation fill:#E8F5EE,stroke:#478368,color:#164734
    classDef agentModel fill:#EAF3FC,stroke:#5C83A9,color:#193652
    classDef error fill:#FCE9E7,stroke:#B75D55,color:#702B25
    class STOP,QUEUE,MANUAL,CONTROLLER,WORKFLOW,ORCH,BUILDER,CONTEXT,TOOLS,SAVE,EXPORT,COMPLETE,API,VIEW component
    class SUMMARY,ACTION,DECISION,TOPIC,BUILD agent
    class SOURCE,RUNS,REPORTS,JSON,MD data
    class RELEASE_GEMMA,RELOAD_GEMMA,READY translation
    class LLM,RELEASE_QWEN agentModel
    class MODEL_FAILED,FAILED error
```

Otomatik ve manuel üretim aynı uygunluk kontrolünü kullanır. Rapor görevi, `model_lifecycle_lock` kilidini alıp aktif toplantı ve açık WebSocket bağlantısı olmadığını doğruladıktan sonra TranslateGemma’yı boşaltır. `AgentOrchestrator`, orijinal konuşma metinlerini kronolojik sırada parçalara böler ve ilk dört ajanı aşağıdaki sırayla Qwen3 8B üzerinde çalıştırır. Bu ajanlar Ollama ile Pydantic şemalarına uyan çıktılar üretir ve kaynak transkript kimliklerini doğrular. Kilit, rapor sonundaki model boşaltma ve yeniden hazırlama işlemleri sonuçlanana kadar tutulur.

| Ajan | Rapor akışındaki görevi |
|---|---|
| [SummaryAgent](backend/src/agents/summary_agent.py) | Her transkript parçasını özetler ve parça özetlerini tek toplantı özetinde birleştirir. |
| [ActionAgent](backend/src/agents/action_agent.py) | Üstlenilen işleri, varsa sorumlusunu ve açıkça belirtilen teslim tarihini çıkarır. |
| [DecisionAgent](backend/src/agents/decision_agent.py) | Alınan kararları ve varsa kararın gerekçesini çıkarır. |
| [TopicAgent](backend/src/agents/topic_agent.py) | Görüşülen ana konuları belirler ve tekrar eden konuları birleştirir. |
| [ReportAgent](backend/src/agents/report_agent.py) | Tamamlanan analizlerin oturum ve iş akışı bilgilerini doğrular. Sonuçları ek model çağrısı yapmadan tek bir `MeetingReport` nesnesinde toplar. |

`agent_runs` dört analiz adımının durumunu kaydeder. `workflow_id`, aynı denemedeki analiz kayıtlarını ve çıktı dosyalarını ilişkilendirir. Dosya yazımı veya doğrulama başarısız olursa `ReportPersistence` rapor kayıtlarını `failed` olarak işaretler. Reports ekranı tamamlanmış Markdown raporlarını listeler. [Rapor iş akışı](backend/src/orchestrator/report_workflow.py) · [Analiz orkestrasyonu](backend/src/orchestrator/agent_orchestrator.py) · [Rapor saklama](backend/src/reports/report_persistence.py)

### Veri modeli

```mermaid
erDiagram
    SESSIONS ||--o{ TRANSCRIPTS : "içerir"
    SESSIONS ||--o{ REPORTS : "üretir"
    SESSIONS ||--o{ AGENT_RUNS : "izler"
    SESSIONS {
        int id PK
        string status
        int save_transcript
        int generate_report
    }
    TRANSCRIPTS {
        int id PK
        int session_id FK
        string direction
        string original_text
        string translated_text
        int start_ms
        int end_ms
    }
    REPORTS {
        int id PK
        int session_id FK
        string format
        string file_path
        string status
    }
    AGENT_RUNS {
        int id PK
        int session_id FK
        string workflow_id
        string agent_name
        string status
    }
    SETTINGS {
        int id PK
        string source_language
        string target_language
        string llm_model
        string stt_model
        int save_transcript
        int auto_generate_report
    }
```

`settings` tek satırlı uygulama ayarıdır. `llm_model` alanı çeviri modelini (`translategemma:4b`) tutar. Qwen model seçimi `AgentConfig` içinde yönetilir. Oturumlar kendi dil ve kayıt tercihlerini taşır. SQLite’a async SQLAlchemy ve `aiosqlite` üzerinden erişilir. Alembic şema sürümünü yönetir. Canlı ve dosya çevirisinde, transkript yazılmadan hemen önce oturum aktifliği ve kayıt izni aynı transaction içinde kontrol edilir. [ORM modelleri](backend/src/models/) · [Migration’lar](backend/migrations/) · [Transkript kayıt noktası](backend/src/controllers/transcript_controller.py)

| Yerel yol | İçerik |
|---|---|
| `data/database/localspeak.db` | Ayarlar, oturumlar, izinli transkriptler, rapor kayıtları ve analiz sonuçları |
| `data/meetings/{session_id}/reports/{workflow_id}/` | `report.md` ve `report.json` |
| `data/weights/whisper/medium/` | Faster Whisper Medium ağırlıkları |
| `data/weights/tts/` | Piper ses modeli ağırlıkları |

### Depo yapısı

```text
backend/
  src/
    routers/ ve controllers/    REST, WebSocket ve oturum kuralları
    schemas/ ve models/         Pydantic sözleşmeleri ve SQLAlchemy tabloları
    audio/ ve streaming/        Konuşma segmentleri ve WebSocket yaşam döngüsü
    pipelines/ ve engines/      Çeviri aşamaları ve model çağrıları
    runtime/                    Model hazırlığı, bağlantılar ve rapor görevleri
    agents/ ve orchestrator/    Toplantı sonrası analiz ve iş akışı
    tools/ ve reports/          Veri erişim araçları ve rapor çıktıları
  migrations/ ve tests/         Alembic ve backend entegrasyon testleri
frontend/                       React, TypeScript, Vite ve TanStack Query
browser_extension/              Manifest V3, Web Audio ve WebRTC
audio_bridge/                   Windows üzerinde bağımsız ses istemcisi
```

## API

Base URL `http://127.0.0.1:8000`. Tam REST sözleşmesi için [Swagger](http://127.0.0.1:8000/docs) ve [router kaynakları](backend/src/routers/).

| İşlem | Metot ve yol |
|---|---|
| Model hazırlığı | `GET /api/models/status` · `POST /api/models/preload` |
| Uygulama ayarları | `GET /api/settings` · `PATCH /api/settings` |
| Oturum başlatma ve kapatma | `POST /api/sessions/start` · `POST /api/sessions/{id}/stop` |
| Oturumları okuma | `GET /api/sessions` · `GET /api/sessions/active` · `GET /api/sessions/{id}` |
| Transkript | `GET /api/transcripts/session/{id}` |
| Metin çevirisi | `POST /api/translation` |
| Multipart ses dosyası çevirisi | `POST /api/pipeline/translate-audio` |
| Canlı ses | `WS /api/streaming/{session_id}/{direction}` |
| Rapor üretimi ve bekleyen işler | `POST /api/reports/session/{session_id}/generate` · `GET /api/reports/generation-status` |
| Rapor işlemleri | `GET /api/reports` · `GET /api/reports/{id}/content` · `GET /api/reports/{id}/download` · `DELETE /api/reports/{id}` |

### WebSocket sözleşmesi

- İki yön aynı `session_id` değerini kullanır. Her yönde bir istemci bağlanabilir. `outgoing` kaynak → hedef, `incoming` hedef → kaynak yönündedir.
- `stream_ready` olayını bekle. Girdi **16.000 Hz, mono, signed PCM16 little-endian** binary karelerinden oluşur. Bir kare **512 örnek, 1.024 bayt, 32 ms**. Sessizlik kareleri de gönderilir.
- `?early_tts=1` ile istemci cümle bazlı ses akışını ister. Backend `stream_ready.early_tts: true` ile bu modu bildirir. `translation_audio_chunk` JSON'u `session_id`, `direction`, `segment_id`, aynı segmentte 1'den başlayan `chunk_index`, `audio_size` ve `audio_format: "wav"` alanlarını taşır. Hemen ardından ilgili binary WAV gelir. Chunk kimliğini, sırasını ve boyutunu doğrula, WAV'ı FIFO sırasıyla oynat.
- `translation_completed` JSON’u metinleri, ölçümleri, zamanları ve varsa `transcript_id` değerini taşır. Early TTS modunda `segment_id` ve `audio_count` bulunur, sonuç ayrıca bir WAV içermez. Eski protokolde `audio_size` ve `audio_format: "wav"` alanları varsa bir sonraki mesaj aynı sonuca ait binary WAV’dır. Boyut eşleşmesini doğrula, oynatma için WAV başlığındaki örnekleme hızını kullan.
- Early TTS `translation_failed` olayı `segment_id`, gönderilmiş WAV sayısını belirten `audio_count` ve `partial_audio` alanlarını taşıyabilir. Daha önce alınan parçalar tekrar oynatılmaz, sonraki segmentler normal işlenir. [Eklenti protokolü ve oynatma kuyruğu](browser_extension/README.md#websocket-protokolü)
- Diğer olaylar `speech_start`, `speech_end`, `speech_discarded`, `translation_failed`, `queue_full`, `error` ve `stream_end`.
- WebSocket’e düz metin `stop` gönderildiğinde backend son segmenti kuyruğa almayı ve kuyruğu boşaltmayı dener. Normal sonuç `stream_end/client_stopped` olayıdır ve oturum aktif kalır. REST üzerinden oturum kapatıldığında yönlere `stream_end/meeting_ended` gider ve bekleyen işler iptal edilebilir.

| Kapanış kodu | Anlamı |
|---|---|
| `1000` | Normal kapanış |
| `1008` | Geçersiz yön, yinelenen bağlantı veya geçersiz/inaktif oturum |
| `1013` | Modeller hazır değil |
| `1011` | Beklenmeyen sunucu hatası |

## Testler

### Frontend ve eklenti

Repo kökünde çalıştır.

```powershell
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
node --test "browser_extension/tests/*.test.*"
```

[İki katılımcılı gerçek görüşme testinde](browser_extension/README.md) tarayıcı sürümünü, iki yönün sonucunu ve mute, yeniden katılma, cihaz değiştirme davranışlarını kaydet.

### Backend model yaşam döngüsü testleri

Bu komut çalışan backend konteynerinde bellek içi SQLite veritabanı ve sahte model yanıtları kullanır. Aktif test oturumu veya GPU gerektirmez.

```powershell
docker compose exec -T backend python -m unittest discover -v -s tests
```

### Backend entegrasyon testleri

Modeller `ready` olduktan sonra yalnızca kendi doğrulaman için bir test oturumu aç. Komutlar gerçek ve aktif bir oturum kimliği kullanır.

```powershell
$testRequest = @{
    title = "Meetlate integration test"
    source_language = "tr"
    target_language = "en"
    save_transcript = 0
    generate_report = 0
}
$testSession = Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8000/api/sessions/start" -ContentType "application/json" -Body ($testRequest | ConvertTo-Json)
$testSessionId = $testSession.id

docker compose exec backend python -m tests.test_streaming_websocket $testSessionId
docker compose exec backend python -m tests.test_bidirectional_websocket $testSessionId
docker compose exec backend python -m tests.test_streaming_transcript $testSessionId 0
```

- Kayıt açık senaryosu için `save_transcript = 1` ile ayrı bir test oturumu aç ve `test_streaming_transcript` komutuna ikinci argüman olarak `1` ver. Yeni oturum açmadan önce kendi ilk test oturumunu kapat.
- `test_streaming_connections` testi oturumu REST üzerinden kapatır. `docker compose exec backend python -m tests.test_streaming_connections $testSessionId` komutunu yalnızca kendi test oturumunda ve en son çalıştır.

### Windows Audio Bridge ile yerel demo

Windows’ta çalıştır. Önce kendi test oturumunu aç ve `$testSessionId` değerini yukarıdaki gibi al.

```powershell
python -m pip install -r audio_bridge/requirements.txt
python audio_bridge/src/devices.py
python audio_bridge/src/websocket_client.py $testSessionId --duration 60
```

Demo, mikrofon sesini backend’e gönderir ve çevrilen WAV’ı yerel ses çıkışında oynatır. `--mic` ve `--speaker` argümanları için cihaz listesindeki güncel kimlikleri kullan. Bu istemci Meet eklentisinden bağımsız çalışır.

## Sorun giderme

| Belirti | Kontrol |
|---|---|
| Model durumu `failed` | Backend loglarını, `data/weights` yollarını ve Ollama bağlantısını kontrol et. `ollama ps` ile çalışan modelleri gör. Sorunu giderdikten sonra toplantı yokken manuel preload ile yeniden dene. |
| Backend Ollama’ya erişemiyor | Windows’ta `/api/tags` uç noktasının yanıt verdiğini ve hem `translategemma:4b` hem de `qwen3:8b` içerdiğini kontrol et. Container bağlantısını aşağıdaki komutla sına. |
| Oturum başlatırken `409` | `/api/sessions/active` üzerinden mevcut oturumu kontrol et. Test için yalnızca kendi oturumunu kapat. |
| Oturum başlatırken `503` | `/api/models/status` ve `/api/reports/generation-status` üzerinden model hazırlığını veya rapor işini kontrol et. TranslateGemma yeniden `ready` olduğunda tekrar dene. |
| Meet paneli gelen sesi açamıyor | Meet sekmesindeyken paneli tarayıcının Meetlate simgesinden yeniden aç. Web arayüzünde aktif oturum olduğundan emin ol. |
| Rapor görünmüyor | Oturum tamamlanmış ve kayıtlı transkript içermeli. Bekleyen işler için `/api/reports/generation-status`, hatalar için backend logları kullanılabilir. |
| Migration sürümü belirsiz | `docker compose exec backend alembic current` ve `docker compose exec backend alembic heads` çıktılarını karşılaştır. |

```powershell
docker compose exec backend python -c "import os, urllib.request; url = os.environ['OLLAMA_BASE_URL'].rstrip('/') + '/api/tags'; print(urllib.request.urlopen(url, timeout=10).status)"
```

## Gizlilik ve kapsam

- Transkript ve otomatik rapor tercihleri varsayılan olarak kapalıdır. Canlı ses çevirisi ham PCM ve WAV’ı kalıcı olarak yazmaz. Kayıt etkinleştirildiğinde transkriptler ve raporlar kişisel veri içerebilir. `.env`, veritabanı, ağırlıklar ve toplantı çıktıları Git dışında tutulur.
- Google Meet’in normal medya trafiği toplantı platformu üzerinden devam eder. Meetlate’in konuşma algılama, çeviri, ses üretimi ve rapor analizi yerelde çalışır.
- Mevcut kurulum tek bilgisayarda, tek aktif oturum ve tek backend worker ile çalışacak şekilde tasarlanmıştır. Portlar host’ta `127.0.0.1` adresine bağlıdır. Ağ üzerinden dağıtım için REST ve WebSocket oturum yetkilendirmesi ile Origin doğrulaması gereklidir.
- Rapor görev kuyruğu bellektedir. Backend yeniden başlarsa bekleyen işler otomatik geri yüklenmez. Tamamlanmış raporlar ve SQLite kayıtları yerel diskte kalır.
- Entegrasyon Google Meet’e odaklanır. Native toplantı istemcileri mevcut entegrasyonun kapsamı dışındadır. Toplantı geçmişiyle sohbet ve yerel RAG planlanıyor.

## Katkı ve lisans

Talha backend, Audio Bridge ve ana entegrasyonu koordine eder. Tarayıcı eklentisinin sorumlusu Furkan’dır. Değişiklikleri küçük bir feature branch’inde hazırla. PR açıklamasına değişen sözleşmeleri, çalıştırdığın testleri ve bilinen kısıtları ekle. [Depo çalışma kuralları](AGENTS.md)

Depodaki [LICENSE](LICENSE) dosyası şu an boş. Proje için dağıtım lisansı bu dosyada henüz belirtilmemiş. Model ağırlıkları ve üçüncü taraf bileşenler kendi lisanslarına tabidir.
