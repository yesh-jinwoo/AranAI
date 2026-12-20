# ARAN AI · Local voice typing
20 December 2026

## Run the demo

From the project root on this Ubuntu desktop with Docker Desktop running, use `bash ops/start-demo.sh`. Open [ARAN AI](http://localhost:5173) in Chrome. Use localhost for the cookie and origin checks. The API uses loopback port 18000 because 8000 was occupied. This demo has a separate persistent database named by the aran-demo Compose project. It uses existing local credentials from the root .env. Use synthetic data only.

Choose English, தமிழ் (experimental) or Auto, tap **Speak** and wait for the listening indicator before speaking. Allow microphone access. Press **Stop** or wait up to 25 seconds. Check names, negations and amounts. Tap **Undo dictation** to try again, edit the draft or press the arrow to send. **Cancel** discards a recording. Never speak credentials. If access is denied, review the microphone permission in the browser's site settings. Typed messages remain available.

Run `bash ops/start-demo.sh stop` to stop the web services without removing the database. The current dedicated Ollama process is a temporary user service. Stop it with `systemctl --user stop aran-demo-ollama`. If the launcher starts a separate native process on a later run it prints that PID and leaves it running when stopping Docker.

## Setup and verification

The launcher expects Docker Compose with override tags, a configured root .env, Python 3, curl and the existing local Qwen3 4B Instruct installation. On this desktop it checks 127.0.0.1 port 11439. The backend reaches that service via Docker Desktop's host.docker.internal. A new build also needs Node and npm. Use the following commands after changing source or on a fresh checkout.

```bash
npm --prefix frontend run voice:setup
npm --prefix frontend run voice:check
bash ops/start-demo.sh --build
npm --prefix frontend test
npm --prefix frontend run build
```

Keep the downloaded assets out of Git. For ordinary frontend development run voice:setup before starting Vite or building the frontend image. The setup downloads public assets from jsDelivr and Hugging Face and checks SHA-256 against frontend/scripts/voice-assets.json. The default is multilingual Whisper Small q8. The optional --tiny flag on both npm scripts selects a smaller, less accurate model. Rebuild after switching. No training or changes to prototype-2 or Qwen3. Runtime dependencies include [Transformers.js](https://github.com/huggingface/transformers), [ONNX Runtime Web](https://github.com/microsoft/onnxruntime), [Whisper Small](https://huggingface.co/onnx-community/whisper-small) and optionally [Whisper Tiny](https://huggingface.co/onnx-community/whisper-tiny). License texts are in frontend/public/licenses. Recheck distribution rights before public release.

The shared composer uses a browser AudioWorklet at 16 kHz. A dedicated local worker performs inference with remote model loading disabled. Only reviewed text uses the existing message API. No server audio endpoint or intentional audio storage was added. Browser memory and microphone permissions remain under browser and OS control. Privacy filters are best effort. The worker terminates on completion, cancellation, navigation and tab hiding. The browser policy permits same-origin microphone access and WebAssembly compilation. Nginx serves .mjs with the correct MIME type.

## Evidence and limits

- 660 backend tests passed with 26 warnings and zero skips against an isolated PostgreSQL test database and OCR runtime. 42 frontend tests passed including ten new dictation cases. TypeScript and the Vite build passed.
- Chrome used injected synthetic eSpeak NG WAV files, without a human microphone. Tiny matched 1 of 4 short English utterances. Small matched 4 of 4. Both failed the one Tamil sentence about a bank theft. These five samples do not estimate population accuracy. Auto language selection and Tanglish speech quality remain unvalidated.
- On Small, review took 27.9–38.2 seconds in the comparison including 5.2 seconds of capture. A separate run reached review at 59.8 seconds before interruption. The completed final 360-pixel Chrome run reached review in 28.6 seconds and verified no premature POST, editable transcription, manual send, a real backend reply and cancellation inside the conversation. Reproduce with Playwright and Chrome using `cd backend && python -m checks.voice_browser /absolute/path/to/hack.wav` and a synthetic six-second English recording of “My account was hacked.”
- The local demo uses a matching cached Phase 7.9 backend image and a fresh Vite production build packaged on the cached Nginx image. A fresh base-image rebuild was interrupted during dependency downloads. The local images, startup and model checks were exercised. A full clean-machine rebuild and actual device accessibility evaluation remain unverified.
- Public rollout remains on hold. Tamil accuracy, latency, multilingual usability, independent review, managed TLS, monitoring, off-host recovery and sustained load remain open. The earlier readiness report covers the pre-voice application.
