import "./pcm.js";

class MeetlateCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.credit = 8;
    this.failed = false;
    this.silence = new Float32Array(128);
    this.encoder = new globalThis.MeetlatePcm(sampleRate, (frame) => {
      if (this.failed) return;
      if (this.credit === 0) {
        this.failed = true;
        this.port.postMessage({ type: "overflow" });
        return;
      }
      this.credit--;
      this.port.postMessage({ type: "pcm", frame }, [frame]);
    });
    this.port.onmessage = ({ data }) => {
      if (data === "ack" && this.credit < 8) this.credit++;
    };
  }

  process(inputs, outputs) {
    if (this.failed) return false;
    const length = outputs[0][0].length;
    if (length !== this.silence.length) this.silence = new Float32Array(length);
    this.encoder.write(inputs[0][0] ?? this.silence);
    // AudioWorklet zero-initializes outputs; the microphone never feeds playback.
    return !this.failed;
  }
}

registerProcessor("meetlate-pcm", MeetlateCapture);
