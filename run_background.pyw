# run_background.pyw
import subprocess
import sys
import os

script_dir = os.path.dirname(os.path.abspath(__file__))
subprocess.Popen(
    [sys.executable, os.path.join(script_dir, "main.py")],
    creationflags=subprocess.CREATE_NO_WINDOW
)
