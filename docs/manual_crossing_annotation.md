# Manual Crossing-Event Annotation Workflow

This workflow will support Milestone 7 counting evaluation once an authorized video is available.

1. Freeze the source video checksum, counting-line coordinates, entry direction, and annotation instructions.
2. Review the video at normal speed, then around each candidate crossing frame-by-frame.
3. Record one row per physical line crossing with `source_id`, `line_id`, source timestamp, source frame index, direction (`entry` or `exit`), and an anonymous annotation-local subject token.
4. Do not use names, face images, or real-world identity. The local token exists only to resolve repeated/re-entry events during annotation.
5. Count a crossing only when the agreed reference point (normally bottom-center of the person's box/feet location) moves fully across the configured line in the defined direction.
6. Mark ambiguous, occluded, or out-of-view cases with a review flag rather than guessing.
7. Have a second annotator independently label a representative subset. Resolve disagreements and update written rules before final scoring.
8. Keep annotations in `data/annotations/`, which is excluded from Git by default unless an explicitly de-identified fixture is approved.

Compare predicted and ground-truth events within a documented time tolerance and matching line/direction. Report unmatched predictions, missed ground-truth events, entry/exit accuracy, MAE, RMSE, and relative error only when the annotation set is complete enough to support them.

