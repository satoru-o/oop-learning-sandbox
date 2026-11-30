from typing import Protocol

from shortener.domain import CodeNotFoundError, Url


class CodeGenerator(Protocol):
    def generate(self) -> str: ...


class UrlRepository(Protocol):
    def save(self, code: str, url: str) -> None: ...

    def find(self, code: str) -> str | None: ...


class ShortenUrl:
    def __init__(self, generator: CodeGenerator, repository: UrlRepository):
        self._generator = generator
        self._repository = repository

    def execute(self, url: str) -> str:
        # 不正な URL なら InvalidUrlError を投げる
        valid_url = Url(url)

        code = self._generator.generate()
        self._repository.save(code, valid_url.value)
        return code


class ResolveUrl:
    def __init__(self, repository: UrlRepository):
        self._repository = repository

    def execute(self, code: str) -> str:
        url = self._repository.find(code)
        if url is None:
            raise CodeNotFoundError(code)
        return url
