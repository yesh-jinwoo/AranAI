// One 25-second recording. Do not send any microphone signal to the speakers.
class VoiceCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.audio = new Float32Array(25 * sampleRate);
    this.used = 0;
    this.port.onmessage = () => this.finish();
  }
  finish() {
    if (!this.audio) return;
    const clip = this.audio.slice(0, this.used);
    this.audio = null;
    this.port.postMessage(clip, [clip.buffer]);
  }
  process(inputs) {
    if (!this.audio) return false;
    const samples = inputs[0]?.[0];
    if (samples) {
      const block = samples.subarray(0, this.audio.length - this.used);
      this.audio.set(block, this.used);
      this.used += block.length;
      if (this.used === this.audio.length) this.finish();
    }
    return Boolean(this.audio);
  }
}
registerProcessor('voice-capture', VoiceCapture);
