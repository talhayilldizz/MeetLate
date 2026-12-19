import "./audio-payload.js";

const { frameBytes, maxWavBytes, isWav } = globalThis.MeetlateAudioPayload;

export class StreamProtocol {
  constructor(sessionId, direction = "outgoing") {
    this.sessionId = sessionId;
    this.direction = direction;
    this.ready = false;
    this.pendingAudio = null;
    this.activeSegment = null;
    this.finishedSegments = new Set();
  }

  read(data) {
    if (this.pendingAudio) {
      const { size, segmentId, chunkIndex } = this.pendingAudio;
      if (!isWav(data) || data.byteLength !== size) {
        throw new Error("Çeviri WAV verisi beklenen biçim veya boyutta değil.");
      }
      this.pendingAudio = null;
      if (segmentId !== undefined) {
        this.activeSegment.nextIndex++;
        return { type: "wav", buffer: data, segmentId, chunkIndex };
      }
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
      if (event.early_tts === true) return { type: event.type, early_tts: true };
    } else if (event.type === "stream_ready") {
      throw new Error("Backend bağlantı açılış olayını tekrar gönderdi.");
    } else if (event.type === "translation_audio_chunk") {
      this.validateSession(event);
      this.validateSegmentId(event.segment_id);
      const segment = this.activeSegment;
      if (this.finishedSegments.has(event.segment_id) ||
          (segment && segment.id !== event.segment_id) ||
          !Number.isSafeInteger(event.chunk_index) || event.chunk_index !== (segment?.nextIndex ?? 1)) {
        throw new Error("Çeviri ses parçası beklenen segment veya sırayla eşleşmiyor.");
      }
      this.validateAudio(event);
      this.activeSegment ??= { id: event.segment_id, nextIndex: 1 };
      this.pendingAudio = { size: event.audio_size, segmentId: event.segment_id, chunkIndex: event.chunk_index };
      return event;
    } else if (event.type === "translation_completed" || event.type === "translation_failed") {
      const completed = event.type === "translation_completed";
      if (completed) this.validateSession(event);
      else if ((Object.hasOwn(event, "session_id") && event.session_id !== this.sessionId) ||
               (Object.hasOwn(event, "direction") && event.direction !== this.direction)) {
        throw new Error("Çeviri etkin ses oturumuyla eşleşmiyor.");
      }
      const hasAudio = Object.hasOwn(event, "audio_size") || Object.hasOwn(event, "audio_format");
      if (hasAudio) {
        this.validateAudio(event);
        if (!completed || this.activeSegment) throw new Error("Çeviri sonucu beklenmeyen WAV verisi içeriyor.");
      }
      this.finishSegment(event);
      if (hasAudio) this.pendingAudio = { size: event.audio_size };
      return event;
    }
    if (event.type === "stream_end" && typeof event.reason === "string") {
      return { type: event.type, reason: event.reason };
    }
    return { type: event.type };
  }

  validateSession(event) {
    if (event.session_id !== this.sessionId || event.direction !== this.direction) {
      throw new Error("Çeviri etkin ses oturumuyla eşleşmiyor.");
    }
  }

  validateAudio(event) {
    if (!Number.isInteger(event.audio_size) || event.audio_size < 44 ||
        event.audio_size > maxWavBytes || event.audio_format !== "wav") {
      throw new Error("Çeviri WAV tanımı geçersiz.");
    }
  }

  validateSegmentId(id) {
    if (typeof id !== "string" || !id.length || id.length > 128 || id.trim() !== id) {
      throw new Error("Çeviri segment kimliği geçersiz.");
    }
  }

  finishSegment(event) {
    if (!Object.hasOwn(event, "segment_id") && !this.activeSegment) return;
    const id = event.segment_id;
    this.validateSegmentId(id);
    const segment = this.activeSegment;
    const receivedCount = segment ? segment.nextIndex - 1 : 0;
    if (this.finishedSegments.has(id) || (segment && segment.id !== id) ||
        (Object.hasOwn(event, "audio_count") && event.audio_count !== receivedCount) ||
        (Object.hasOwn(event, "partial_audio") && event.partial_audio !== (receivedCount > 0))) {
      throw new Error("Çeviri sonucu beklenen segment veya ses parçası sayısıyla eşleşmiyor.");
    }
    this.finishedSegments.add(id);
    this.activeSegment = null;
  }
}
