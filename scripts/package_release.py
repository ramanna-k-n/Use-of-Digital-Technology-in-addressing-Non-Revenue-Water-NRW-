import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ZIP = ROOT / "smart-nrw-v2.zip"

EXCLUDE_DIRS = {
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".idea",
    ".vscode",
    ".system_generated",
    "tmp",
}

EXCLUDE_EXTS = {
    ".pyc",
    ".pyo",
    ".log",
}

EXCLUDE_FILES = {
    "smart-nrw-v2.zip",
    "smart-nrw.zip",
}

def create_zip():
    if OUTPUT_ZIP.exists():
        OUTPUT_ZIP.unlink()

    print(f"Packaging {ROOT} -> {OUTPUT_ZIP}...")
    file_count = 0
    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(ROOT):
            # Prune excluded directories in-place so os.walk doesn't descend into them
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]

            for file in files:
                if file in EXCLUDE_FILES or any(file.endswith(ext) for ext in EXCLUDE_EXTS):
                    continue
                file_path = Path(root) / file
                arcname = file_path.relative_to(ROOT)
                zipf.write(file_path, arcname)
                file_count += 1

    zip_size_mb = OUTPUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"Archive created successfully: {OUTPUT_ZIP}")
    print(f"Files compressed: {file_count}")
    print(f"Total size: {zip_size_mb:.2f} MB")

if __name__ == "__main__":
    create_zip()
