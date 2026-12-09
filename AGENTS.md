# Engineering Instructions

These instructions apply to the entire repository.

## Product boundaries

- Build privacy-preserving, aggregate visitor analytics. Never add facial recognition, cross-camera re-identification, or persistent visitor identities.
- Treat tracker IDs as temporary identifiers scoped to one video or camera session.
- Never infer nationality, race, or ethnicity from images. Nationality analytics may only consume authorized aggregate external data or clearly labeled synthetic demonstration data.
- Keep age estimation optional and disabled by default. Do not retain face crops, facial images, embeddings, or biometric templates.
- Do not connect to real CCTV or RTSP sources without explicit authorization.

## Engineering practices

- Target Python 3.11 and keep CPU-only execution supported. Hardware acceleration must be optional.
- Keep video input, detection, tracking, counting, aggregation, storage, and visualization independently testable and replaceable.
- Put adjustable paths, thresholds, geometry, and intervals in YAML configuration rather than source code.
- Use source-media timestamps for offline analytics, never processing wall-clock time.
- Prefer typed, readable implementations and explicit expected-error handling over unnecessary abstractions.
- Use structured logging; do not use `print` in library code.
- Use synthetic fixtures and mocked model output for unit tests. Tests must not require downloading weights or copyrighted footage.
- Preserve user files and unrelated changes. Never commit videos, weights, databases, generated outputs, credentials, or private data.

## Verification and reporting

- Run the narrowest relevant tests while developing, followed by the full test suite for completed milestones.
- Do not claim accuracy, performance, or successful integration without actual measured results and appropriate ground truth.
- If an authorized video, model weights, hardware, or ground truth is absent, record the affected item as blocked rather than complete.
- Update `PLAN.md` with completed work, validation commands, actual results, and blockers at the end of each implementation session.
- Document dependency and model licenses before proposing commercial deployment.

