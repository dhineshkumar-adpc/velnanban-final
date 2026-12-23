"""AppLock: password hash + recovery code. Password-ஐ file-ல் நேரடியாக வைப்பதில்லை."""
import hashlib, hmac, secrets


def _hash(text, salt):
    return hashlib.pbkdf2_hmac("sha256", text.encode(), bytes.fromhex(salt), 100_000).hex()


def create(password):
    """(config-ல் வைக்க வேண்டியது, ஒரு தடவை மட்டும் காட்டும் recovery code)."""
    if not 4 <= len(password) <= 64:
        raise ValueError("Password 4 முதல் 64 எழுத்து வேண்டும்.")
    code, salt = secrets.token_hex(6).upper(), secrets.token_hex(16)
    return dict(salt=salt, pw=_hash(password, salt), rc=_hash(code, salt)), code


def check(lock, password):
    return hmac.compare_digest(_hash(password, lock["salt"]), lock["pw"])


def check_code(lock, code):
    code = code.replace(" ", "").replace("-", "").upper()
    return hmac.compare_digest(_hash(code, lock["salt"]), lock["rc"])
