# Security and verification

The application runs as the desktop user and does not need root privileges at runtime. It reads playback monitor samples and processes sound locally through FFmpeg. It does not record audio files or upload audio. A separate recovery process restores routing if the equalizer exits unexpectedly.

Configuration is saved under ~/.config/spectrum-desk. Engine logs are saved under ~/.cache/spectrum-desk; the azmq control socket is stored in a private runtime directory.

Review the source and build from a tag if preferred. Releases contain SHA256SUMS and GitHub artifact attestations. Verify an asset using `gh attestation verify FILE --repo szen1zzz/spectrum-desk`. A checksum alone does not prove authenticity. Never treat a download count or passing badge as an audit.

CodeQL, Bandit and pip-audit run in CI. Dependency findings are not automatically suppressed. Dependabot checks Python dependencies and workflow actions weekly. Security reports are retained as workflow artifacts. Runtime behavior on real audio and window systems requires manual testing in addition to container checks.
