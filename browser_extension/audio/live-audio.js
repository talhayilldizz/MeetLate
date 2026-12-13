(() => {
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
      if (this.closed) return;
      if (this.queue.length >= 3) {
        onFailure("Çeviri sesi kuyruğu doldu. Çeviri durduruldu.");
        return;
      }
      this.queue.push(wav);
      if (this.queue.length === 1) void this.playNext(onEnd, onFailure);
    }

    async playNext(onEnd, onFailure) {
      if (!this.queue.length || this.closed) return;
      try {
        const buffer = await this.context.decodeAudioData(this.queue[0]);
        if (this.closed) return;
        this.player = this.context.createBufferSource();
        this.player.buffer = buffer;
        this.player.connect(this.destination);
        this.player.onended = () => {
          this.player.disconnect();
          this.player = undefined;
          this.queue.shift();
          onEnd();
          void this.playNext(onEnd, onFailure);
        };
        this.player.start();
      } catch {
        if (!this.closed) onFailure("Çevirinin WAV sesi açılamadı.");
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
      if (this.player) {
        this.player.onended = null;
        this.player.stop();
        this.player.disconnect();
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
