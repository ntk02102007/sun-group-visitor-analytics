# Privacy, Ethics, and Limitations

## Current privacy controls

- Tracking IDs are temporary and scoped to one processing session.
- Facial recognition, cross-camera identity matching, and biometric template storage are out of scope.
- Raw video, weights, generated outputs, databases, and private annotations are ignored by Git.
- Age estimation is disabled by default and no age model is included in the current prototype.
- Nationality, race, and ethnicity are never inferred from appearance. Any future nationality chart must use authorized external aggregates or clearly labeled synthetic demonstration data that cannot be linked to video tracks.

## Measurement semantics

- A crossing event is not necessarily a unique visitor. Track fragmentation can count one physical person under multiple temporary IDs.
- Visible occupancy is the number of current tracked observations inside an ROI; it is not the same as true occupancy.
- Estimated occupancy is only meaningful when a reliable initial occupancy and complete entry/exit coverage are available.
- Dwell time means first-to-last observation duration for a temporary track, not a person's total visit duration. It may include short occlusion gaps during which ByteTrack preserves the ID.
- The optional privacy export blurs the upper portion of tracked person boxes. It is a best-effort heuristic, not a face detector or guarantee that all identifying details are obscured.
- No accuracy claim is valid without representative ground truth and a documented evaluation protocol.

## Known sources of error

Occlusion, dense crowds, shadows, reflections, unusual camera angles, low light, motion blur, compression, frame loss, perspective, line placement, detector misses, tracker fragmentation, and ID switches can affect all downstream metrics. Per-camera validation is required.

Age-group models may have unequal performance across populations, cameras, and image quality. Any future evaluation requires authorization, representative labels, uncertainty reporting, coverage and Unknown rates, and a model/license review. Exact chronological age claims are prohibited.

## Data governance before CCTV use

Before real CCTV integration, obtain authorization and document purpose limitation, lawful basis, retention, access control, encryption, audit, signage/notice requirements, incident response, and deletion. Confirm compliance with applicable Vietnamese law and organizational policy with qualified privacy/legal reviewers. This document is an engineering assessment, not legal advice.

