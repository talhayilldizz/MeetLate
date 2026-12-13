/* Shared by the Meet page and the standalone loopback. */
(() => {
  const maxBytes = 2 * 1024 * 1024;

  function isWav(bytes) {
    if (!(bytes instanceof ArrayBuffer) || bytes.byteLength < 44 || bytes.byteLength > maxBytes) {
      return false;
    }
    const header = new DataView(bytes);
    return header.getUint32(0) === 0x52494646 && header.getUint32(8) === 0x57415645;
  }

  async function readWav(file) {
    if (file.size > maxBytes) throw new Error("En fazla 2 MB boyutunda bir WAV seç.");
    const bytes = await file.arrayBuffer();
    if (!isWav(bytes)) throw new Error("Geçerli bir RIFF WAV dosyası seç.");
    return bytes;
  }

  class WavRoute {
    constructor() {
      this.context = new AudioContext();
      this.destination = this.context.createMediaStreamDestination();
      this.destination.channelCount = 1;
      this.track = this.destination.stream.getAudioTracks()[0];
      this.track.enabled = false;
    }

    async prepare(bytes) {
      if (!isWav(bytes)) throw new Error("Geçerli bir RIFF WAV dosyası seç.");
      const buffer = await this.context.decodeAudioData(bytes);
      if (buffer.duration > 15) throw new Error("En fazla 15 saniyelik bir WAV seç.");
      if (this.context.state === "closed") throw new Error("Ses denemesi durduruldu.");
      this.source = this.context.createBufferSource();
      this.source.buffer = buffer;
      this.source.connect(this.destination);
    }

    play(onEnd) {
      this.source.onended = onEnd;
      this.track.enabled = true;
      this.source.start();
    }

    close() {
      this.track.enabled = false;
      this.track.stop();
      if (this.source) {
        this.source.onended = null;
        this.source.disconnect();
      }
      if (this.context.state !== "closed") void this.context.close().catch(() => {});
    }
  }

  globalThis.MeetlateWav = Object.freeze({ WavRoute, isWav, readWav });
})();
