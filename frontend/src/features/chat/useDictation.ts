import { useEffect, useRef, useState } from 'react';
import { detectSensitiveInput } from '@/lib/sensitiveInput';

type Stage = 'idle' | 'loading' | 'permission' | 'listening' | 'transcribing';
export type Language = 'english' | 'tamil' | 'auto';

// Dictation can spell a code out or insert punctuation between its digits.
export function spokenSecret(text: string) {
  const plain = text.normalize('NFKC').replace(/[,.-]/g, ' ');
  return /(?:\bo\s*t\s*p\b|\bpin\b|\bc\s*v\s*v\b|verification code|ஓடிபி|பின் எண்).{0,18}(?:(?:one|two|three|four|five|six|seven|eight|nine|zero|ஒன்று|இரண்டு|மூன்று|நான்கு|ஐந்து|ஆறு|ஏழு|எட்டு|ஒன்பது|பூஜ்ஜியம்|\p{Nd})\s*){3,}/iu.test(plain)
    || /(?:\p{Nd}\s*){13,}/u.test(plain);
}

export function useDictation(disabled: boolean, insert: (text: string) => void) {
  const [stage, setStage] = useState<Stage>('idle');
  const [notice, setNotice] = useState('');
  const [language, setLanguage] = useState<Language>('english');
  const [seconds, setSeconds] = useState(0);
  const active = useRef<{ cancel: (reason?: string) => void; stop: () => void } | null>(null);
  const busy = stage !== 'idle';
  const tamil = language === 'tamil';

  useEffect(() => {
    if (disabled) active.current?.cancel();
  }, [disabled]);
  useEffect(() => {
    const cancel = () => active.current?.cancel();
    const hidden = () => { if (document.hidden) cancel(); };
    window.addEventListener('pagehide', cancel);
    document.addEventListener('visibilitychange', hidden);
    return () => {
      window.removeEventListener('pagehide', cancel);
      document.removeEventListener('visibilitychange', hidden);
      cancel();
    };
  }, []);

  function start() {
    if (disabled || active.current) return;
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia ||
        !window.AudioContext || !window.AudioWorkletNode || !window.Worker) {
      setNotice('Voice typing needs a supported browser on HTTPS or localhost.');
      return;
    }
    setNotice('');
    setStage('loading');
    let worker: Worker | undefined;
    let stream: MediaStream | undefined;
    let context: AudioContext | undefined;
    let node: AudioWorkletNode | undefined;
    let timer: number;
    let deadline: number;
    const release = () => {
      window.clearInterval(timer);
      stream?.getTracks().forEach(track => track.stop());
      node?.disconnect();
      if (context && context.state !== 'closed') void context.close();
      context = undefined;
    };
    function cancel(reason = '') {
      if (active.current !== session) return;
      active.current = null;
      window.clearTimeout(deadline);
      release();
      worker?.terminate();
      setStage('idle');
      setNotice(reason);
    }
    function stop() {
      setStage('transcribing');
      node?.port.postMessage('stop');
      window.clearInterval(timer);
    }
    const session = { cancel, stop };
    active.current = session;
    const timeout = (ms: number) => {
      window.clearTimeout(deadline);
      deadline = window.setTimeout(() => cancel('Voice typing timed out. Please try again.'), ms);
    };
    const unavailable = () => cancel('Voice typing could not load. Check the local speech files or try another browser.');
    try {
      context = new AudioContext({ sampleRate: 16000 });
      void context.resume().catch(unavailable);
      worker = new Worker('/voice-worker.js', { type: 'module' });
      worker.onerror = event => { event.preventDefault(); unavailable(); };
      worker.onmessage = async ({ data }) => {
        if (active.current !== session) return;
        if (data.type === 'result') {
          const text = typeof data.text === 'string' ? data.text.trim() : '';
          if (!text) return cancel('No speech detected. Try again closer to the microphone.');
          if (detectSensitiveInput(text) || spokenSecret(text)) {
            return cancel(tamil ? 'ரகசிய எண்கள் அல்லது கடவுச்சொற்கள் இல்லாமல் மீண்டும் பேசுங்கள்.'
              : 'Private details detected. Please repeat without passwords, codes or account numbers.');
          }
          cancel();
          insert(text);
          return;
        }
        if (data.type !== 'ready' || !context) return unavailable();
        try {
          setStage('permission');
          timeout(60000);
          await context.audioWorklet.addModule('/voice-capture.js');
          if (active.current !== session) return;
          const mic = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 }, video: false });
          if (active.current !== session) {
            mic.getTracks().forEach(track => track.stop());
            return;
          }
          stream = mic;
          mic.getAudioTracks()[0].onended = () => cancel('Microphone disconnected. Try again.');
          node = new AudioWorkletNode(context, 'voice-capture');
          node.onprocessorerror = unavailable;
          node.port.onmessage = ({ data: audio }: MessageEvent<Float32Array>) => {
            if (active.current !== session) return;
            release();
            setStage('transcribing');
            if (audio.length < 8000 || !audio.some(sample => Math.abs(sample) > 0.01)) {
              cancel('No speech detected. Try again closer to the microphone.');
              return;
            }
            timeout(90000);
            worker?.postMessage({ audio, language }, [audio.buffer]);
          };
          context.createMediaStreamSource(stream).connect(node);
          node.connect(context.destination);
          setSeconds(0);
          setStage('listening');
          timeout(27000);
          const began = performance.now();
          timer = window.setInterval(() => {
            const elapsed = Math.floor((performance.now() - began) / 1000);
            setSeconds(elapsed);
            if (elapsed >= 25) stop();
          }, 250);
        } catch (error) {
          cancel(error instanceof DOMException && error.name === 'NotAllowedError'
            ? 'Microphone access is blocked. Allow microphone access for this site to try again.'
            : 'Could not start the microphone. Check your device and try again.');
        }
      };
      timeout(120000);
      worker.postMessage({ type: 'load' });
    } catch {
      unavailable();
    }
  }

  const status = {
    idle: notice,
    loading: tamil ? 'குரல் பதிவுக்குத் தயாராகிறது…' : 'Preparing on-device voice typing…',
    permission: tamil ? 'பேசுவதற்கு மைக்ரோஃபோனை அனுமதிக்கவும்.' : 'Allow microphone access to start speaking.',
    listening: tamil ? `பேசுங்கள் · இன்னும் ${25 - seconds} விநாடிகள்` : `Listening · ${25 - seconds}s left. Press Stop when finished.`,
    transcribing: tamil ? 'குரலை எழுத்தாக மாற்றுகிறோம்…' : 'Turning speech into text on this device…',
  }[stage];
  return { stage, busy, status, tamil, clearNotice: () => setNotice(''), language, setLanguage, start,
    stop: () => active.current?.stop(), cancel: () => active.current?.cancel() };
}
