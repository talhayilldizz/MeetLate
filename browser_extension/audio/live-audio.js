(() => {
  class LiveAudio {
    constructor() {
      this.context = new AudioContext();
      this.destination = this.context.createMediaStreamDestination();
      this.destination.channelCount = 1;
      this.track = this.destination.stream.getAudioTracks()[0];
      this.track.enabled = false;
      this.queue = [];
      this.closed = false;
    }

    async prepare(workletUrl, original, onFrame, onFailure) {
      await this.context.audioWorklet.addModule(workletUrl);
      if (this.closed) return;
      this.microphone = this.context.createMediaStreamSource(new MediaStream([original]));
      this.capture = new AudioWorkletNode(this.context, "meetlate-pcm", {
        channelCount: 1,
        channelCountMode: "explicit",
        outputChannelCount: [1],
      });
      this.capture.port.onmessage = ({ data }) => {
        if (data.type === "pcm") onFrame(data.frame);
        if (data.type === "overflow") onFailure("Mikrofon kuyruğu doldu. Çeviri durduruldu.");
      };
      this.capture.onprocessorerror = () => onFailure("Mikrofon işleme modülü durdu.");
    }

    start() {
      this.track.enabled = true;
      this.capture.connect(this.context.destination);
      this.microphone.connect(this.capture);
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
      this.track.enabled = false;
      this.track.stop();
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
      this.microphone?.disconnect();
      void this.context.close().catch(() => {});
    }
  }

  globalThis.MeetlateLiveAudio = LiveAudio;
})();
