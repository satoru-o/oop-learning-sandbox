import hmac
import string

CODE_LENGTH = 7
CODE_CHARS = string.ascii_uppercase + string.ascii_lowercase + string.digits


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
        number = int.from_bytes(hmac_url.digest(), "big")
        # 62で割った余りを下の桁から CODE_LENGTH 回取り、62進数の1桁ずつを文字にする
        hash_code = ""
        for _ in range(CODE_LENGTH):
            number, digit = divmod(number, len(CODE_CHARS))
            hash_code += CODE_CHARS[digit]
        return hash_code
