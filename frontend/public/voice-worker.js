// The only input to inference is a bounded mono PCM buffer. No remote model fallback.
import { env, pipeline } from '/voice-assets/transformers.min.js';

env.allowRemoteModels = false;
env.allowLocalModels = true;
env.localModelPath = '/voice-assets/';
env.useBrowserCache = false;
env.backends.onnx.wasm.wasmPaths = self.location.origin + '/voice-assets/';
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;

let transcribe;
self.onmessage = async ({ data }) => {
  try {
    if (data.type === 'load') {
      transcribe = await pipeline('automatic-speech-recognition', 'whisper', {
        device: 'wasm', dtype: 'q8',
      });
      self.postMessage({ type: 'ready' });
      return;
    }
    const { audio, language } = data;
    if (!(audio instanceof Float32Array) || audio.length > 400000 ||
        !['english', 'tamil', 'auto'].includes(language)) throw new Error();
    const result = await transcribe(audio, {
      ...(language === 'auto' ? {} : { language }),
      task: 'transcribe', max_new_tokens: 160, do_sample: false,
    });
    self.postMessage({ type: 'result', text: result.text.trim() });
  } catch {
    self.postMessage({ type: 'error' });
  }
};
