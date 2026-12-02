from shortener.adapters import InMemoryUrlRepository
from shortener.cli import Cli
from shortener.usecases import ResolveUrl, ShortenUrl


class FixedCodeGenerator:
    """いつも同じコードを返す、テスト用のコード生成器"""

    def __init__(self, code: str):
        self.code = code

    def generate(self, url: str) -> str:
        return self.code


def make_cli() -> Cli:
    """main の代わりに組み立てる。ShortenUrl と ResolveUrl に同じ保存先を渡す"""
    repository = InMemoryUrlRepository()
    return Cli(
        shorten_url=ShortenUrl(generator=FixedCodeGenerator("abc123"), repository=repository),
        resolve_url=ResolveUrl(repository=repository),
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
