import hashlib
import secrets


def make_key() -> str:
    """A long random key. Shown once, never stored."""
    return "adk_" + secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    """What we store in the database instead of the key."""
    return hashlib.sha256(key.encode()).hexdigest()


TENANTS = {
    "Acme": "11111111-1111-1111-1111-111111111111",
    "Globex": "22222222-2222-2222-2222-222222222222",
}

if __name__ == "__main__":
    from pathlib import Path

    env_lines = []
    for name, tenant_id in TENANTS.items():
        key = make_key()
        env_lines.append(f"{name.upper()}_API_KEY={key}")
        print(
            "INSERT INTO api_keys (tenant_id, key_hash, label) VALUES "
            f"('{tenant_id}', '{hash_key(key)}', '{name} test key');"
        )

    env_path = Path(".env")
    existing = [
        line for line in env_path.read_text().splitlines()
        if not line.startswith(("ACME_API_KEY=", "GLOBEX_API_KEY="))
    ]
    env_path.write_text("\n".join(existing + env_lines) + "\n")
    print("\nKeys were written into .env (old key lines were replaced). Keys are not shown here.")