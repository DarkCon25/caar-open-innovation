"""Create local demo secrets in .env without printing their values."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
env_path = root / ".env"
current = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
values = {
    "CAAR_GATEWAY_SIGNING_SECRET": secrets.token_urlsafe(48),
    "CAAR_OUEDKNISS_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_BANKS_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_GARAGE_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_TELEMATICS_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_INSURTECH_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_EXPERT_CLIENT_SECRET": secrets.token_urlsafe(24),
    "CAAR_SECURITY_ADMIN_TOKEN": secrets.token_urlsafe(32),
}
lines = current.splitlines()
for key, value in values.items():
    prefix = key + "="
    existing = next((i for i, line in enumerate(lines) if line.startswith(prefix)), None)
    if existing is None:
        lines.append(prefix + value)
    elif not lines[existing][len(prefix):].strip() or (key == "CAAR_SECURITY_ADMIN_TOKEN" and lines[existing][len(prefix):].strip() == "generate-a-private-admin-token-before-enabling-admin-routes"):
        lines[existing] = prefix + value
env_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
print("Local Gateway signing key, demo partner secrets and admin token are ready in .env. Values were not displayed.")
