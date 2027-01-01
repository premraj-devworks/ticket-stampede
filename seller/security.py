import hashlib
import hmac
import secrets
import time
import jwt

ROUNDS = 600_000

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ROUNDS)
    return f"pbkdf2_sha256${ROUNDS}${salt}${digest.hex()}"

def verify_password(password: str, value: str) -> bool:
    try:
        scheme, rounds, salt, digest = value.split("$")
        if scheme != "pbkdf2_sha256" or int(rounds) != ROUNDS:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False

def make_token(user_id: str, secret: str) -> str:
    now = int(time.time())
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + 3600, "iss": "ticket-stampede"},
                      secret, algorithm="HS256")

def read_token(token: str, secret: str) -> str:
    return jwt.decode(token, secret, algorithms=["HS256"], issuer="ticket-stampede",
                      options={"require": ["exp", "iat", "sub"]})["sub"]
