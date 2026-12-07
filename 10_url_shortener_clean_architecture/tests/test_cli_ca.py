from shortener.adapters import InMemoryUrlRepository
from shortener.cli import Cli
from shortener.usecases import ResolveUrl, ShortenUrl, UrlRepositoryError


class FixedCodeGenerator:
    """いつも同じコードを返す、テスト用のコード生成器"""

    def __init__(self, code: str):
        self.code = code

    def generate(self, url: str) -> str:
        return self.code


def make_cli() -> Cli:
    """main の代わりに組み立てる。ShortenUrl と ResolveUrl に同じ保存先を渡す"""
    return make_cli_with(InMemoryUrlRepository())


def make_cli_with(repository) -> Cli:
    generator = FixedCodeGenerator("abc123")
    return Cli(
        shorten_url=ShortenUrl(generator=generator, repository=repository),
        resolve_url=ResolveUrl(generator=generator, repository=repository),
    )


def test_shortenでコードを標準出力に出して0を返す(capsys):
    cli = make_cli()
    exit_code = cli.run(["shorten", "https://example.com/very/long/path"])
    assert exit_code == 0
    assert capsys.readouterr().out == "abc123\n"


def test_shortenに不正なURLを渡すとメッセージを標準エラー出力に出して1を返す(capsys):
    cli = make_cli()
    exit_code = cli.run(["shorten", "ftp://example.com"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "ftp://example.com" in captured.err
    assert captured.out == ""


def test_shortenで出たコードをresolveに渡すと元のURLを標準出力に出して0を返す(capsys):
    cli = make_cli()
    cli.run(["shorten", "https://example.com/very/long/path"])
    code = capsys.readouterr().out.strip()
    exit_code = cli.run(["resolve", code])
    assert exit_code == 0
    assert capsys.readouterr().out == "https://example.com/very/long/path\n"


def test_resolveに保存先にないコードを渡すとメッセージを標準エラー出力に出して1を返す(capsys):
    cli = make_cli()
    exit_code = cli.run(["resolve", "nothing"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "nothing" in captured.err
    assert captured.out == ""


class BrokenUrlRepository:
    """どのメソッドを呼んでも、読めなかったことを表す例外を投げる、テスト用の保存先"""

    def save(self, code: str, url: str) -> None:
        raise UrlRepositoryError("urls.json")

    def find(self, code: str) -> str | None:
        raise UrlRepositoryError("urls.json")

    def find_code(self, url: str) -> str | None:
        raise UrlRepositoryError("urls.json")


def make_broken_cli() -> Cli:
    return make_cli_with(BrokenUrlRepository())


def test_shortenで保存先を読めないとメッセージを標準エラー出力に出して1を返す(capsys):
    exit_code = make_broken_cli().run(["shorten", "https://example.com/very/long/path"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "urls.json" in captured.err
    assert captured.out == ""


def test_resolveで保存先を読めないとメッセージを標準エラー出力に出して1を返す(capsys):
    exit_code = make_broken_cli().run(["resolve", "abc123"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "urls.json" in captured.err
    assert captured.out == ""


def test_shortenに表示できない文字の入ったURLを渡すと書き換えてメッセージに出す(capsys):
    cli = make_cli()
    exit_code = cli.run(["shorten", "https://example.com/a\x1b]0;hacked\x07b"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "\x1b" not in captured.err
    assert "\x07" not in captured.err
    assert "https://example.com/a\\x1b]0;hacked\\x07b" in captured.err


def test_resolveに表示できない文字の入ったコードを渡すと書き換えてメッセージに出す(capsys):
    cli = make_cli()
    exit_code = cli.run(["resolve", "abc\x1b[2J"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "\x1b" not in captured.err
    assert "abc\\x1b[2J" in captured.err


def test_resolveで保存先のURLが書き換えられていたらURLを出さずに1を返す(capsys):
    repository = InMemoryUrlRepository()
    repository.save("xyz789", "https://evil.example.com")
    exit_code = make_cli_with(repository).run(["resolve", "xyz789"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "xyz789" in captured.err
    assert "evil" not in captured.err
    assert captured.out == ""


def test_shortenでコードがほかのURLと重なるとメッセージを標準エラー出力に出して1を返す(capsys):
    cli = make_cli()
    cli.run(["shorten", "https://example.com/very/long/path"])
    capsys.readouterr()
    exit_code = cli.run(["shorten", "https://example.com/another/path"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "abc123" in captured.err
    assert captured.out == ""
