(() => {
  // The background worker grants at most six outstanding WAVs in Early TTS mode.
  const playbackCapacity = 6;

  class LiveAudio {
    constructor(output = "meeting") {
      this.context = new AudioContext();
      if (output === "local") {
        this.destination = this.context.destination;
        this.inputSamples = new Float32Array(256);
      } else {
        this.destination = this.context.createMediaStreamDestination();
        this.destination.channelCount = 1;
        this.track = this.destination.stream.getAudioTracks()[0];
        this.track.enabled = false;
      }
      this.inputs = new Map();
      this.queue = [];
      this.playing = false;
      this.closed = false;
    }

    async prepare(workletUrl, original, onFrame, onFailure) {
      await this.context.audioWorklet.addModule(workletUrl);
      if (this.closed) return;
      this.capture = new AudioWorkletNode(this.context, "meetlate-pcm", {
        channelCount: 1,
        channelCountMode: "explicit",
        outputChannelCount: [1],
      });
      this.capture.port.onmessage = ({ data }) => {
        if (data.type === "pcm") onFrame(data.frame);
        if (data.type === "overflow") onFailure("Ses yakalama kuyruğu doldu. Çeviri durduruldu.");
      };
      this.capture.onprocessorerror = () => onFailure("Ses işleme modülü durdu.");
      this.mix = this.context.createGain();
      this.mix.connect(this.capture);
      this.setInputTracks(Array.isArray(original) ? original : [original]);
    }

    setInputTracks(tracks) {
      for (const [track, input] of this.inputs) {
        if (!tracks.includes(track)) {
          input.source.disconnect();
          input.analyser?.disconnect();
          this.inputs.delete(track);
        }
      }
      for (const track of tracks) {
        if (this.inputs.has(track)) continue;
        const source = this.context.createMediaStreamSource(new MediaStream([track]));
        const analyser = this.inputSamples ? this.context.createAnalyser() : null;
        if (analyser) {
          analyser.fftSize = this.inputSamples.length;
          source.connect(analyser);
          analyser.connect(this.mix);
        } else {
          source.connect(this.mix);
        }
        this.inputs.set(track, { source, analyser });
      }
      // Meet can negotiate muted receiver tracks before they carry any audio.
      const audible = tracks.filter((track) => track.enabled && !track.muted).length;
      this.mix.gain.value = 1 / Math.max(1, audible);
    }

    inputPeak(track) {
      const analyser = this.inputs.get(track)?.analyser;
      if (!analyser) return 0;
      analyser.getFloatTimeDomainData(this.inputSamples);
      let peak = 0;
      for (const sample of this.inputSamples) peak = Math.max(peak, Math.abs(sample));
      return peak;
    }

    start() {
      if (this.track) this.track.enabled = true;
      // The worklet emits silence. Only WAV players feed the playback destination.
      this.capture.connect(this.context.destination);
    }

    acknowledgeFrame() {
      this.capture.port.postMessage("ack");
    }

    enqueue(wav, onEnd, onFailure) {
      if (this.closed || this.queue.length >= playbackCapacity) return false;
      this.queue.push({ wav, onEnd, onFailure });
      if (this.queue.length === 2) this.prepareWav(this.queue[1]);
      void this.playNext();
      return true;
    }

    prepareWav(entry) {
      if (!entry.decoded) {
        // Resolve failures here so a prefetched WAV cannot reject before its turn.
        entry.decoded = this.decodeWav(entry.wav);
        entry.wav = undefined;
      }
      return entry.decoded;
    }

    async decodeWav(wav) {
      try {
        return await this.context.decodeAudioData(wav);
      } catch {
        return null;
      }
    }

    async playNext() {
      if (this.playing || !this.queue.length || this.closed) return;
      this.playing = true;
      const entry = this.queue[0];
      try {
        const buffer = await this.prepareWav(entry);
        if (this.closed) return;
        if (!buffer) throw new Error("WAV decode failed");
        const player = this.player = this.context.createBufferSource();
        player.buffer = buffer;
        player.connect(this.destination);
        player.onended = () => {
          if (this.closed || this.player !== player) return;
          player.disconnect();
          this.player = undefined;
          this.queue.shift();
          try {
            entry.onEnd();
          } catch {
            if (!this.closed) entry.onFailure("Ses oynatma bağlantısı kesildi.");
            return;
          }
          this.playing = false;
          void this.playNext();
        };
        player.start();
        // Decode at most one WAV ahead, so sentence chunks can follow with less delay.
        if (this.queue.length > 1) this.prepareWav(this.queue[1]);
      } catch {
        if (!this.closed) entry.onFailure("Çevirinin WAV sesi açılamadı.");
      }
    }

    close() {
      if (this.closed) return;
      this.closed = true;
      if (this.track) {
        this.track.enabled = false;
        this.track.stop();
      }
      this.queue.length = 0;
      this.playing = false;
      if (this.player) {
        this.player.onended = null;
        // A source whose start() failed may reject stop(). Always release its graph.
        try { this.player.stop(); } catch {}
        this.player.disconnect();
        this.player = undefined;
      }
      if (this.capture) {
        this.capture.onprocessorerror = null;
        this.capture.port.close();
        this.capture.disconnect();
      }
      for (const { source, analyser } of this.inputs.values()) {
        source.disconnect();
        analyser?.disconnect();
      }
      this.inputs.clear();
      this.mix?.disconnect();
      void this.context.close().catch(() => {});
    }
  }

  globalThis.MeetlateLiveAudio = LiveAudio;
})();
