// AudioWorklet that forwards microphone samples to the main thread in ~85 ms batches.
// (Plain JS in /public because worklets are loaded by URL, outside the bundler.)
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.batch = new Float32Array(4096);
    this.filled = 0;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;
    let offset = 0;
    while (offset < channel.length) {
      const room = this.batch.length - this.filled;
      const n = Math.min(room, channel.length - offset);
      this.batch.set(channel.subarray(offset, offset + n), this.filled);
      this.filled += n;
      offset += n;
      if (this.filled === this.batch.length) {
        this.port.postMessage(this.batch.slice(0));
        this.filled = 0;
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
