import re

import pytest
from shortener.adapters import (
    HashCodeGenerator,
    InMemoryUrlRepository,
    JsonFileUrlRepository,
)


def test_書き留めたコードでURLを取り出せる():
    repository = InMemoryUrlRepository()
    repository.save("abc123", "https://example.com/very/long/path")
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_ハッシュの生成器は7文字のコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    for i in range(100):
        code = generator.generate(f"https://example.com/{i}")
        assert len(code) == 7, code


def test_ハッシュの生成器は英数字だけのコードを返す():
    generator = HashCodeGenerator(salt="test-salt")
    for i in range(100):
        code = generator.generate(f"https://example.com/{i}")
        assert re.fullmatch(r"[A-Za-z0-9]+", code), code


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


def test_JSONファイルの保存先は書き留めたコードでURLを取り出せる(tmp_path):
    repository = JsonFileUrlRepository(path=str(tmp_path / "urls.json"))
    repository.save("abc123", "https://example.com/very/long/path")
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_JSONファイルの保存先は別のインスタンスからも書き留めたURLを取り出せる(tmp_path):
    # プログラムを終えて起動し直した状態を、同じパスの2つのインスタンスで作る
    path = str(tmp_path / "urls.json")
    JsonFileUrlRepository(path=path).save(
        "abc123", "https://example.com/very/long/path")
    assert JsonFileUrlRepository(path=path).find(
        "abc123") == "https://example.com/very/long/path"


def test_JSONファイルの保存先はファイルがなければ作る(tmp_path):
    path = tmp_path / "urls.json"
    JsonFileUrlRepository(path=str(path))
    assert path.exists()


def test_JSONファイルの保存先は書き留めていないコードにNoneを返す(tmp_path):
    repository = JsonFileUrlRepository(path=str(tmp_path / "urls.json"))
    assert repository.find("nothing") is None


def test_JSONファイルの保存先はURLからコードを引ける(tmp_path):
    repository = JsonFileUrlRepository(path=str(tmp_path / "urls.json"))
    repository.save("abc123", "https://example.com/very/long/path")
    assert repository.find_code("https://example.com/very/long/path") == "abc123"
    assert repository.find_code("https://example.com/another/path") is None


def test_JSONファイルの保存先は書き込みの途中で失敗しても前の中身が残る(tmp_path):
    path = str(tmp_path / "urls.json")
    repository = JsonFileUrlRepository(path=path)
    repository.save("abc123", "https://example.com/very/long/path")
    # JSON にできない値を渡すと、json.dump は書けるところまで書いてから TypeError を投げる
    with pytest.raises(TypeError):
        repository.save("bad", object())  # type: ignore[arg-type]
    assert JsonFileUrlRepository(path=path).find(
        "abc123") == "https://example.com/very/long/path"
