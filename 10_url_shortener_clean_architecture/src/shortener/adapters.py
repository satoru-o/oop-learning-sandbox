import fcntl
import hmac
import json
import os
import string
from collections.abc import Iterator
from contextlib import contextmanager

from shortener.usecases import UrlRepositoryError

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


class JsonFileUrlRepository:
    def __init__(self, path: str):
        self._path = path
        directory = os.path.dirname(self._path)
        # "urls.json" のようにディレクトリを含まないパスなら、dirname は "" になり、作るものがない
        if directory:
            # ディレクトリがなければ持ち主だけの権限で作る。もうあれば何もしない
            os.makedirs(directory, mode=0o700, exist_ok=True)
        with self._lock():
            if not os.path.exists(self._path):
                self._write({})

    def save(self, code: str, url: str) -> None:
        # 読んでから書くまでのあいだに、ほかのプログラムやスレッドが書くと、その1件が消える
        with self._lock():
            data = self._load()
            data[code] = url
            self._write(data)

    def find(self, code: str) -> str | None:
        return self._load().get(code)

    def find_code(self, url: str) -> str | None:
        for saved_code, saved_url in self._load().items():
            if url == saved_url:
                return saved_code
        return None

    def _load(self) -> dict[str, str]:
        try:
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
        except ValueError as e:
            # json.JSONDecodeError と UnicodeDecodeError は、どちらも ValueError の仲間
            raise UrlRepositoryError(f"{self._path}（{e}）") from e
        if not isinstance(data, dict) or not all(
            isinstance(code, str) and isinstance(url, str) for code, url in data.items()
        ):
            raise UrlRepositoryError(f'{self._path}（{{"コード": "URL"}} の形ではありません）')
        return data

    @contextmanager
    def _lock(self) -> Iterator[None]:
        # urls.json は os.replace で毎回別のファイルに入れ替わるので、ロックは別の .lock に取る
        fd = os.open(self._path + ".lock", os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            # 閉じるとロックも外れる
            os.close(fd)

    def _write(self, data: dict[str, str]) -> None:
        # 別のファイルに書き終えてから名前を付け替え、半分だけ書かれたファイルを残さない
        tmp_path = self._path + ".tmp"
        # 中身を書く前に持ち主だけの権限にし、書いている途中でもほかの利用者に読ませない
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        # os.open の 0o600 は新しく作るときだけ効く。前の失敗で残った .tmp のために付け直す
        os.fchmod(fd, 0o600)
        with open(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_path, self._path)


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
