import base64
import hmac

CODE_LENGTH = 7


class InMemoryUrlRepository:
    def __init__(self):
        self._table = {}

    def save(self, code: str, url: str) -> None:
        self._table[code] = url

    def find(self, code: str) -> str | None:
        return self._table.get(code)

    def find_code(self, url: str) -> str | None:
        for saved_code, saved_url in self._table.items():
            if url == saved_url:
                return saved_code
        return None


class HashCodeGenerator:
    def __init__(self, salt: str):
        self._encoded_salt = salt.encode()

    def generate(self, url: str) -> str:
        encoded_url = url.encode()
        hmac_url = hmac.new(self._encoded_salt, encoded_url, "sha256")
        hash_code = base64.urlsafe_b64encode(
            hmac_url.digest()).decode()[:CODE_LENGTH]
        return hash_code
