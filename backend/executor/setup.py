"""
Pulls the sandbox images once. Run from backend/:  python -m executor.setup

The sandbox uses `--pull never`, so a missing image fails fast instead of
stalling a candidate's first submission on a 1 GB download.
"""
import subprocess

from .sandbox import LANGUAGES

if __name__ == "__main__":
    for lang, cfg in LANGUAGES.items():
        print(f"Pulling {cfg['image']} ({lang})...")
        subprocess.run(["docker", "pull", cfg["image"]], check=True)
    print("Sandbox images ready.")
