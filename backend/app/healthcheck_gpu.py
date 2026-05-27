"""Smoke test: confirms CUDA is visible and faster-whisper can load on GPU.

Run inside the worker container at boot. Exits 0 on success, 1 on failure.
Prints a single-line "GPU OK" / "GPU FAIL: <reason>" so it is easy to grep
in docker logs.
"""

import sys

from faster_whisper import WhisperModel

from app.config import settings


def main() -> int:
    try:
        model = WhisperModel(
            "tiny",
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        del model
        print("GPU OK")
        return 0
    except Exception as exc:
        print(f"GPU FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
