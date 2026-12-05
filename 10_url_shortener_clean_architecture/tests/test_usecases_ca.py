import pytest
from shortener.adapters import (
    HashCodeGenerator,
    InMemoryUrlRepository,
    JsonFileUrlRepository,
)
from shortener.domain import CodeNotFoundError, InvalidUrlError
from shortener.usecases import ResolveUrl, ShortenUrl


class FixedCodeGenerator:
    """いつも同じコードを返す、テスト用のコード生成器"""

    def __init__(self, code: str):
        self.code = code

    def generate(self, url: str) -> str:
        return self.code


class SequenceCodeGenerator:
    """呼ばれるたびに、渡されたコードを先頭から順に返す、テスト用のコード生成器"""

    def __init__(self, *codes: str):
        self.codes = list(codes)

    def generate(self, url: str) -> str:
        return self.codes.pop(0)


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


def test_不正なURLを渡すと例外を投げる():
    shorten = ShortenUrl(generator=FixedCodeGenerator("abc123"),
                         repository=InMemoryUrlRepository())
    with pytest.raises(InvalidUrlError, match="ftp://example.com"):
        shorten.execute("ftp://example.com")


def test_不正なURLを渡したあとそのコードで引くと見つからない():
    repository = InMemoryUrlRepository()
    shorten = ShortenUrl(generator=FixedCodeGenerator(
        "abc123"), repository=repository)
    resolve = ResolveUrl(repository=repository)
    with pytest.raises(InvalidUrlError):
        shorten.execute("ftp://example.com")
    with pytest.raises(CodeNotFoundError):
        resolve.execute("abc123")


def test_同じURLを2回短縮すると同じコードを返す():
    shorten = ShortenUrl(generator=SequenceCodeGenerator("abc123", "xyz789"),
                         repository=InMemoryUrlRepository())
    first = shorten.execute("https://example.com/very/long/path")
    second = shorten.execute("https://example.com/very/long/path")
    assert first == "abc123"
    assert second == "abc123"


def test_違うURLを短縮すると違うコードを返す():
    shorten = ShortenUrl(generator=SequenceCodeGenerator("abc123", "xyz789"),
                         repository=InMemoryUrlRepository())
    first = shorten.execute("https://example.com/very/long/path")
    second = shorten.execute("https://example.com/another/path")
    assert first == "abc123"
    assert second == "xyz789"


def test_ハッシュの生成器で短縮したコードで元のURLを取り出せる():
    generator = HashCodeGenerator(salt="test-salt")
    repository = InMemoryUrlRepository()
    shorten = ShortenUrl(generator=generator, repository=repository)
    resolve = ResolveUrl(repository=repository)
    code = shorten.execute("https://example.com/very/long/path")
    assert code == generator.generate("https://example.com/very/long/path")
    assert resolve.execute(code) == "https://example.com/very/long/path"


def test_JSONファイルの保存先で短縮したコードで別のプログラムから元のURLを取り出せる(tmp_path):
    # shorten と resolve を別々に起動した状態を、同じパスの別々の保存先で作る
    path = str(tmp_path / "urls.json")
    shorten_url = ShortenUrl(generator=FixedCodeGenerator("abc123"),
                             repository=JsonFileUrlRepository(path=path))
    resolve_url = ResolveUrl(repository=JsonFileUrlRepository(path=path))
    code = shorten_url.execute("https://example.com/very/long/path")
    assert resolve_url.execute(code) == "https://example.com/very/long/path"
