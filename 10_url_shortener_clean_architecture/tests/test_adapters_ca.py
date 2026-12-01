import re

from shortener.adapters import HashCodeGenerator, InMemoryUrlRepository


def test_書き留めたコードでURLを取り出せる():
    repository = InMemoryUrlRepository()
    repository.save("abc123", "https://example.com/very/long/path")
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_ハッシュの生成器は7文字のコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    code = generator.generate("https://example.com/very/long/path")
    assert len(code) == 7


def test_ハッシュの生成器は英数字とハイフンとアンダースコアだけのコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    for i in range(100):
        code = generator.generate(f"https://example.com/{i}")
        assert re.fullmatch(r"[A-Za-z0-9_-]+", code), code


def test_ハッシュの生成器は同じURLに同じコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    first = generator.generate("https://example.com/very/long/path")
    second = generator.generate("https://example.com/very/long/path")
    assert first == second


def test_ハッシュの生成器は違うURLに違うコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    first = generator.generate("https://example.com/very/long/path")
    second = generator.generate("https://example.com/another/path")
    assert first != second


def test_ソルトが違うと同じURLでも違うコードを返す():
    first = HashCodeGenerator(salt="test-salt").generate(
        "https://example.com/very/long/path")
    second = HashCodeGenerator(salt="another-salt").generate(
        "https://example.com/very/long/path")
    assert first != second
