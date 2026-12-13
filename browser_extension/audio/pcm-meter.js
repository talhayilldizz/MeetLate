(() => {
  function dbfs(amplitude) {
    return amplitude > 0 ? 20 * Math.log10(amplitude / 32768) : null;
  }

  class PcmMeter {
    frames = 0;
    sent = 0;
    windowFrames = 0;
    sumSquares = 0;
    peak = 0;
    maxPeak = 0;

    add(frame) {
      if (!(frame instanceof ArrayBuffer) || frame.byteLength !== 1024) return;
      const view = new DataView(frame);
      for (let offset = 0; offset < frame.byteLength; offset += 2) {
        const sample = view.getInt16(offset, true);
        this.sumSquares += sample * sample;
        this.peak = Math.max(this.peak, Math.abs(sample));
      }
      this.frames++;
      this.windowFrames++;
      this.maxPeak = Math.max(this.maxPeak, this.peak);
    }

    takeWindow() {
      const result = {
        windowFrames: this.windowFrames,
        rms: this.windowFrames ? dbfs(Math.sqrt(this.sumSquares / (this.windowFrames * 512))) : null,
        peak: dbfs(this.peak),
        maxPeak: dbfs(this.maxPeak),
      };
      this.windowFrames = 0;
      this.sumSquares = 0;
      this.peak = 0;
      return result;
    }
  }

  globalThis.MeetlatePcmMeter = PcmMeter;
})();
