"""Generate isolated localhost credentials once. Never read the existing .env files."""

import secrets
from pathlib import Path

root = Path(".local")
root.mkdir(exist_ok=True)
env = root / "stack.env"
if not env.exists():
    with env.open("x") as f:
        env.chmod(0o600)
        for key in [
            "POSTGRES_PASSWORD",
            "SERVICE_TOKEN",
            "AUTH_SECRET",
            "LOCAL_DEMO_SECRET",
        ]:
            print(key + "=" + secrets.token_hex(32), file=f)
        print("AUTH_URL=http://localhost:3000", file=f)
