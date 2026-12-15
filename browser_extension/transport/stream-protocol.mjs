import "./audio-payload.js";

const { frameBytes, maxWavBytes, isWav } = globalThis.MeetlateAudioPayload;

export class StreamProtocol {
  constructor(sessionId, direction = "outgoing") {
    this.sessionId = sessionId;
    this.direction = direction;
    this.ready = false;
    this.audioSize = 0;
  }

  read(data) {
    if (this.audioSize) {
      if (!isWav(data) || data.byteLength !== this.audioSize) {
        throw new Error("Çeviri WAV verisi beklenen biçim veya boyutta değil.");
      }
      this.audioSize = 0;
      return { type: "wav", buffer: data };
    }
    if (typeof data !== "string" || data.length > 64 * 1024) {
      throw new Error("Yerel ses bağlantısında beklenmeyen mesaj.");
    }
    const event = JSON.parse(data);
    if (!event || typeof event.type !== "string") throw new Error("Geçersiz backend olayı.");
    if (!this.ready) {
      if (event.type !== "stream_ready" || event.session_id !== this.sessionId ||
          event.direction !== this.direction || event.sample_rate !== 16000 ||
          event.channels !== 1 || event.frame_bytes !== frameBytes) {
        throw new Error("Backend ses yönü veya beklenen PCM biçimini bildirmedi.");
      }
      this.ready = true;
    } else if (event.type === "stream_ready") {
      throw new Error("Backend bağlantı açılış olayını tekrar gönderdi.");
    } else if (event.type === "translation_completed") {
      if (event.session_id !== this.sessionId || event.direction !== this.direction) {
        throw new Error("Çeviri etkin ses oturumuyla eşleşmiyor.");
      }
      if (Object.hasOwn(event, "audio_size")) {
        if (!Number.isInteger(event.audio_size) || event.audio_size < 44 ||
            event.audio_size > maxWavBytes || event.audio_format !== "wav") {
          throw new Error("Çeviri WAV tanımı geçersiz.");
        }
        this.audioSize = event.audio_size;
      }
    }
    if (event.type === "stream_end" && typeof event.reason === "string") {
      return { type: event.type, reason: event.reason };
    }
    return { type: event.type };
  }
}
