from typing import Protocol

from shortener.domain import CodeCollisionError, CodeNotFoundError, Url, UrlTamperedError


class CodeGenerator(Protocol):
    def generate(self, url: str) -> str: ...


class UrlRepositoryError(Exception):
    """保存先を読めないエラー。UrlRepository を満たす保存先は、読めないときにこれを投げる"""


class UrlRepository(Protocol):
    def save(self, code: str, url: str) -> None: ...

    def find(self, code: str) -> str | None: ...

    def find_code(self, url: str) -> str | None: ...


class ShortenUrl:
    def __init__(self, generator: CodeGenerator, repository: UrlRepository):
        self._generator = generator
        self._repository = repository

    def execute(self, url: str) -> str:
        # 不正な URL なら InvalidUrlError を投げる
        valid_url = Url(url)

        # URL がすでに登録済みか調べ、存在すれば code 取得
        code = self._repository.find_code(valid_url.value)

        if code is not None:
            return code

        # URL が新規ならば新しく code を発行し登録
        code = self._generator.generate(valid_url.value)
        # find_code で見つからなかったので、このコードで引けるのは違う URL。上書きしない
        if self._repository.find(code) is not None:
            raise CodeCollisionError(code)
        self._repository.save(code, valid_url.value)
        return code


class ResolveUrl:
    def __init__(self, generator: CodeGenerator, repository: UrlRepository):
        self._generator = generator
        self._repository = repository

    def execute(self, code: str) -> str:
        url = self._repository.find(code)
        if url is None:
            raise CodeNotFoundError(code)
        # コードは URL から作ったもの。計算し直して合わなければ、保存先の URL が書き換えられている
        if self._generator.generate(url) != code:
            raise UrlTamperedError(code)
        return url
