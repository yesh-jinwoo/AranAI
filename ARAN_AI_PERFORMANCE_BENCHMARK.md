# ARAN AI — Phase 6.9 Performance & Resource Benchmark

## Hardware & Runtime Environment
- **Host:** Ubuntu Linux, AMD Ryzen 7 7730U, 16 GB RAM, CPU-only local inference.
- **Database:** PostgreSQL 16 (`postgres:16-alpine` on `127.0.0.1:56561`).
- **Local LLM:** Ollama `0.13.5` (`qwen3:4b-instruct`, `Q4_K_M`, `OLLAMA_NUM_PARALLEL=1`).

## Measured Operation Latencies

| Operation | Sample / Scope | Median Latency | p95 / Max Latency | Notes |
|---|---|---|---|---|
| `prototype-2` Cold Model Load | `1` load | `80.33 ms` | — | `82,721` params, SHA-256 verified |
| ML + Scope-Gate Inference | `240` cases | `1.868 ms` | `2.055 ms` p95 (`4.619 ms` max) | CPU |
| PostgreSQL RAG Retrieval | `40` queries | `1.740 ms` | `5.425 ms` p95 | `15` active sources, `17` sections |
| Session + Incident Authorization | `5` runs | `11.30 ms` | — | `GET /api/v1/incidents/{id}` |
| Privacy Validation (`reject_sensitive_text`) | `5` runs | `0.0271 ms` | — | Regex + zero-width strip |
| Multi-Turn Deterministic Chat | `150` turns | `20.1 ms` | `32.3 ms` p95 | `LLM_ENABLED=false` |
| Live Qwen3 Chat / Draft Turns | `5` LLM turns | `36.84 s` | `45.40 s` max | CPU `qwen3:4b-instruct` (`15.66–45.40 s`) |
| Docker Tesseract OCR (`analyze`) | `5` docs (PNG/JPG/PDF/TXT/TA) | `868.7 ms` | `1,137.5 ms` max | `aran-phase69-backend:latest` |
| Approved PDF Export + Validation | `5` runs | `163.19 ms` | — | WeasyPrint A4 + `pypdf` metadata strip |
| Bounded Concurrency (`5` users) | `5` parallel flows | `1.84 s` total | — | All `5/5` chat + approve + PDF `200 OK` |

## Limitations
- CPU-only `qwen3:4b-instruct` inference (`15–45 s`) is the primary latency bottleneck and can hit timeouts under concurrent load (`OLLAMA_NUM_PARALLEL=1`).
- Workstation benchmarks do not represent multi-node enterprise production throughput.
