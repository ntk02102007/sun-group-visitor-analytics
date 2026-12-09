# Test Video Authorization Status

## Requested source

- URL: <https://www.youtube.com/watch?v=F7_BwCS6r5M>
- Title reported by YouTube metadata: *Ambient video relaxing at SFO Terminal 3. Background video. People watching.*
- Uploader: FrogwatcherFilms
- Duration: 326 seconds (5:26)
- Reported maximum format: 1920×1080 at 29 FPS
- Upload date reported by metadata: 2017-04-20

Metadata was inspected on 2026-12-09 without downloading the footage. The extractor did not report a Creative Commons or other reusable license. Public availability does not by itself establish permission to download, copy, or analyze the video.

## Authorization and acquisition record

On 2026-12-09, the user explicitly confirmed that they have permission to download and use this video for the project. The confirmation should be retained with the project's governance records; this engineering note does not independently verify the underlying rights.

An MP4 video-only copy was downloaded as YouTube format 136 to `data/raw/airport_sfo_authorized.mp4`.

- SHA-256: `89794eca1870ccbb7b58e73ea149d26144a8674ec44d8d76e8da4264af5fade8`
- Resolution: 1280×720
- FPS: 29.0
- Frame count: 9,458
- OpenCV duration: 326.137931 seconds
- Decode check: first and final frames decoded successfully

The video remains excluded from Git. Its ROI and counting line in `configs/youtube_airport.yaml` are provisional demonstration geometry and must be visually calibrated before counts are interpreted.

Record the permitted uses and retention/deletion date before testing. Do not commit the file.

