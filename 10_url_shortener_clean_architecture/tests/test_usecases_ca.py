import pytest
from shortener.adapters import InMemoryUrlRepository
from shortener.domain import CodeNotFoundError
from shortener.usecases import ResolveUrl, ShortenUrl


class FixedCodeGenerator:
    """いつも同じコードを返す、テスト用のコード生成器"""

    def __init__(self, code: str):
        self.code = code

    def generate(self) -> str:
        return self.code


def test_長いURLを渡すと短いコードを返す():
    shorten = ShortenUrl(generator=FixedCodeGenerator("abc123"),
                         repository=InMemoryUrlRepository())
    assert shorten.execute("https://example.com/very/long/path") == "abc123"


def test_作ったコードとURLを保存先に書き留める():
    repository = InMemoryUrlRepository()
    shorten = ShortenUrl(generator=FixedCodeGenerator(
        "abc123"), repository=repository)
    shorten.execute("https://example.com/very/long/path")
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_コードを渡すと保存先に書き留めた元のURLを返す():
    repository = InMemoryUrlRepository()
    repository.save("abc123", "https://example.com/very/long/path")
    resolve = ResolveUrl(repository=repository)
    assert resolve.execute("abc123") == "https://example.com/very/long/path"


def test_短縮して返ってきたコードで元のURLを取り出せる():
    repository = InMemoryUrlRepository()
    shorten = ShortenUrl(generator=FixedCodeGenerator(
        "abc123"), repository=repository)
    resolve = ResolveUrl(repository=repository)
    code = shorten.execute("https://example.com/very/long/path")
    assert resolve.execute(code) == "https://example.com/very/long/path"


def test_保存先にないコードを渡すと例外を投げる():
    resolve = ResolveUrl(repository=InMemoryUrlRepository())
    with pytest.raises(CodeNotFoundError, match="nothing"):
        resolve.execute("nothing")
