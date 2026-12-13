(() => {
  const targetRate = 16000;
  const frameSamples = 512;
  const taps = 64;
  const phases = 128;

  class PcmEncoder {
    constructor(inputRate, sendFrame) {
      this.inputRate = inputRate;
      this.sendFrame = sendFrame;
      this.history = new Float32Array(taps);
      this.cursor = 0;
      this.phase = 0;
      this.frame = new DataView(new ArrayBuffer(frameSamples * 2));
      this.length = 0;

      const cutoff = 0.45 * Math.min(1, targetRate / inputRate);
      this.filters = Array.from({ length: phases }, (_, phase) => {
        const weights = Float32Array.from({ length: taps }, (_, index) => {
          const offset = index - (taps / 2 - 1) - phase / phases;
          const angle = 2 * Math.PI * cutoff * offset;
          const sinc = angle === 0 ? 1 : Math.sin(angle) / angle;
          const window = 0.5 - 0.5 * Math.cos(2 * Math.PI * index / (taps - 1));
          return sinc * window;
        });
        const sum = weights.reduce((total, weight) => total + weight, 0);
        return weights.map((weight) => weight / sum);
      });
    }

    write(samples) {
      for (const sample of samples) {
        this.history[this.cursor] = sample;
        this.phase += targetRate;
        while (this.phase >= this.inputRate) {
          this.phase -= this.inputRate;
          const weights = this.filters[Math.floor(this.phase * phases / targetRate)];
          let value = 0;
          for (let tap = 0; tap < taps; tap++) {
            value += this.history[(this.cursor - tap) & (taps - 1)] * weights[tap];
          }
          const pcm = Math.max(-32768, Math.min(32767, Math.round(value * 32768)));
          this.frame.setInt16(this.length * 2, pcm, true);
          this.length++;
          if (this.length === frameSamples) {
            const frame = this.frame.buffer;
            this.frame = new DataView(new ArrayBuffer(frameSamples * 2));
            this.length = 0;
            this.sendFrame(frame);
          }
        }
        this.cursor = (this.cursor + 1) & (taps - 1);
      }
    }
  }

  globalThis.MeetlatePcm = PcmEncoder;
})();
