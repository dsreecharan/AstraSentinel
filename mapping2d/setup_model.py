"""Explicit model installation and offline smoke test (no live video required)."""
import argparse
import hashlib
import time
from .semantic import MODEL, REVISION, MODEL_DIR, MODEL_FILES, Backend
from integrated_feed import WIDTH, HEIGHT

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--cpu", action="store_true", help="Force CPU for the smoke test")
    args = p.parse_args()
    if not args.check_only:
        from huggingface_hub import snapshot_download
        snapshot_download(MODEL, revision=REVISION, local_dir=str(MODEL_DIR),
                          allow_patterns=list(MODEL_FILES))
    for name in MODEL_FILES:
        path = MODEL_DIR / name
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing or empty model file: {path}")
        print(f"{name}: {path.stat().st_size} bytes")
    with (MODEL_DIR / "model.safetensors").open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != "6ae39addd01de6b1b8bde2cf677d43a5cd733424b8d186de3f95d1c51fee23f9":
        raise RuntimeError("Model weights checksum mismatch")
    print("Weights SHA256 verified")
    backend = Backend(prefer_cuda=not args.cpu)
    frame = bytes(WIDTH * HEIGHT * 3)
    backend.predict(frame)
    start = time.perf_counter()
    for _ in range(3):
        grid = backend.predict(frame)
    print(f"Semantic device: {backend.description}")
    print(f"Mean warmed inference + classification: {(time.perf_counter()-start)*1000/3:.1f} ms")
    print(f"Offline inference OK: {grid.shape}")

if __name__ == "__main__":
    main()
