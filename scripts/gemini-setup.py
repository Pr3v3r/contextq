"""Configure Gemini locally without printing or importing legacy credentials."""
import getpass
import os
import re
from pathlib import Path

from configure import env

key = getpass.getpass("Gemini API key (hidden; use a confirmed free-tier project): ").strip()
if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
    raise SystemExit("Invalid key format; configuration unchanged.")
model = input("Gemini model [gemini-3.5-flash-lite]: ").strip() or "gemini-3.5-flash-lite"
if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
    raise SystemExit("Invalid model name; configuration unchanged.")
if input("Allow document passages and chat context to be sent to Google? [y/N] ").lower() != "y":
    raise SystemExit("Configuration unchanged.")
lines = [line for line in env.read_text().splitlines() if not re.match(r"^(?:ANSWER_MODE|GEMINI_MODEL|GEMINI_API_KEY)=", line)]
lines += ["ANSWER_MODE=gemini", "GEMINI_MODEL=" + model, "GEMINI_API_KEY=" + key]
fd = os.open(env, os.O_WRONLY | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("\n".join(lines) + "\n")
env.chmod(0o600)
print("Gemini configured. No API request made.")
