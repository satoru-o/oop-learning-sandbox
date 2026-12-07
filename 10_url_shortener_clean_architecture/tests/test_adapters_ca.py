import multiprocessing
import re
import stat
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import pytest
from shortener.adapters import (
    HashCodeGenerator,
    InMemoryUrlRepository,
    JsonFileUrlRepository,
)
from shortener.usecases import UrlRepositoryError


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


def test_JSONファイルの保存先はディレクトリがなければ作る(tmp_path):
    path = tmp_path / "nodir" / "urls.json"
    JsonFileUrlRepository(path=str(path))
    assert path.exists()


def test_JSONファイルの保存先は2段続けてないディレクトリも作る(tmp_path):
    # 初めて使うマシンでは ~/.local/share/ もないことがある
    path = tmp_path / "a" / "b" / "urls.json"
    JsonFileUrlRepository(path=str(path))
    assert path.exists()


def test_JSONファイルの保存先は作ったディレクトリを持ち主だけの権限にする(tmp_path):
    directory = tmp_path / "nodir"
    JsonFileUrlRepository(path=str(directory / "urls.json"))
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700


def test_JSONファイルの保存先はもうあるディレクトリの権限を変えない(tmp_path):
    directory = tmp_path / "existing"
    directory.mkdir()
    directory.chmod(0o755)
    path = directory / "urls.json"
    JsonFileUrlRepository(path=str(path))
    assert path.exists()
    assert stat.S_IMODE(directory.stat().st_mode) == 0o755


def test_JSONファイルの保存先は作ったディレクトリに書き留められる(tmp_path):
    repository = JsonFileUrlRepository(path=str(tmp_path / "nodir" / "urls.json"))
    repository.save("abc123", "https://example.com/very/long/path")
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_JSONファイルの保存先はディレクトリを含まないパスならその場に作る(tmp_path, monkeypatch):
    # "urls.json" だけを渡すと、今いるディレクトリに作る
    monkeypatch.chdir(tmp_path)
    JsonFileUrlRepository(path="urls.json")
    assert (tmp_path / "urls.json").exists()


@pytest.mark.parametrize(
    "content",
    [
        b'{"abc',  # JSON の途中で切れている
        b"\xff",  # UTF-8 として読めない
        b"[]",  # JSON として正しいが dict でない
        b'{"abc123": 1}',  # URL が文字列でない
    ],
)
def test_JSONファイルの保存先は壊れたファイルを読むと例外を投げる(tmp_path, content):
    path = tmp_path / "urls.json"
    path.write_bytes(content)
    repository = JsonFileUrlRepository(path=str(path))
    with pytest.raises(UrlRepositoryError, match="urls.json"):
        repository.find("abc123")
    with pytest.raises(UrlRepositoryError):
        repository.find_code("https://example.com/very/long/path")


def test_JSONファイルの保存先は壊れたファイルを上書きしない(tmp_path):
    path = tmp_path / "urls.json"
    path.write_bytes(b'{"abc')
    repository = JsonFileUrlRepository(path=str(path))
    with pytest.raises(UrlRepositoryError):
        repository.save("abc123", "https://example.com/very/long/path")
    assert path.read_bytes() == b'{"abc'


def test_JSONファイルの保存先は作ったファイルを持ち主だけの権限にする(tmp_path):
    path = tmp_path / "urls.json"
    JsonFileUrlRepository(path=str(path))
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_JSONファイルの保存先は書き留めるとファイルを持ち主だけの権限にする(tmp_path):
    path = tmp_path / "urls.json"
    path.write_text("{}", encoding="utf-8")
    path.chmod(0o644)
    JsonFileUrlRepository(path=str(path)).save("abc123", "https://example.com/very/long/path")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_JSONファイルの保存先は前の失敗で残った一時ファイルの権限を引き継がない(tmp_path):
    path = tmp_path / "urls.json"
    # ファイルがあれば __init__ は書かないので、残った .tmp を最初に開くのは save になる
    path.write_text("{}", encoding="utf-8")
    tmp = tmp_path / "urls.json.tmp"
    tmp.write_text("", encoding="utf-8")
    tmp.chmod(0o644)
    JsonFileUrlRepository(path=str(path)).save("abc123", "https://example.com/very/long/path")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


WORKERS = 8
SAVES_PER_WORKER = 20


def save_many(path: str, worker: int) -> None:
    """1つのプロセスかスレッドで、ほかと重ならないコードを SAVES_PER_WORKER 件書き留める"""
    repository = JsonFileUrlRepository(path=path)
    for i in range(SAVES_PER_WORKER):
        repository.save(f"w{worker}n{i}", f"https://example.com/{worker}/{i}")


def assert_all_saved(path: str) -> None:
    repository = JsonFileUrlRepository(path=path)
    for worker in range(WORKERS):
        for i in range(SAVES_PER_WORKER):
            assert repository.find(f"w{worker}n{i}") == f"https://example.com/{worker}/{i}"


def test_JSONファイルの保存先は別々のプロセスが同時に書き留めても1件も消えない(tmp_path):
    path = str(tmp_path / "urls.json")
    # 別々に起動した shorten を、fork で作った別々のプロセスで再現する
    with ProcessPoolExecutor(WORKERS, mp_context=multiprocessing.get_context("fork")) as executor:
        list(executor.map(save_many, [path] * WORKERS, range(WORKERS)))
    assert_all_saved(path)


def test_JSONファイルの保存先は別々のスレッドが同時に書き留めても1件も消えない(tmp_path):
    path = str(tmp_path / "urls.json")
    # T11 の HTTP の入口は、リクエストごとにスレッドで動く
    with ThreadPoolExecutor(WORKERS) as executor:
        list(executor.map(save_many, [path] * WORKERS, range(WORKERS)))
    assert_all_saved(path)


def test_JSONファイルの保存先はロック用のファイルを持ち主だけの権限にする(tmp_path):
    JsonFileUrlRepository(path=str(tmp_path / "urls.json"))
    assert stat.S_IMODE((tmp_path / "urls.json.lock").stat().st_mode) == 0o600
