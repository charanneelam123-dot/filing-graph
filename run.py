import os
import subprocess
import sys
import venv
from pathlib import Path

root = Path(__file__).resolve().parent
env = root / ".venv"
if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Run with Python 3.12 (on Windows: py -3.12 run.py).")
    if not env.exists():
        venv.create(env, with_pip=True)
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(
        [exe, "-m", "pip", "install", "-r", root / "requirements.txt"], check=True
    )
    subprocess.run([exe, root / "reproduce.py", *sys.argv[1:]], check=True)
