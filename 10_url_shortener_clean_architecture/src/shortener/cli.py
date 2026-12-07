import argparse
import sys

from shortener.domain import (
    CodeCollisionError,
    CodeNotFoundError,
    InvalidUrlError,
    UrlTamperedError,
)
from shortener.usecases import ResolveUrl, ShortenUrl, UrlRepositoryError


class Cli:
    def __init__(self, shorten_url: ShortenUrl, resolve_url: ResolveUrl):
        self._shorten_url = shorten_url
        self._resolve_url = resolve_url
        self._parser = self._build_parser()

    def run(self, argv: list[str]) -> int:
        args = self._parser.parse_args(argv)
        if args.command == "shorten":
            try:
                generated_code = self._shorten_url.execute(args.url)
            except InvalidUrlError as e:
                print(f"不正な URL です: {_printable(str(e))}", file=sys.stderr)
                return 1
            except CodeCollisionError as e:
                print(f"コードがほかの URL と重なりました: {_printable(str(e))}", file=sys.stderr)
                return 1
            except UrlRepositoryError as e:
                print(f"保存先のファイルを読めません: {_printable(str(e))}", file=sys.stderr)
                return 1
            print(f"{generated_code}")
            return 0

        if args.command == "resolve":
            try:
                resolved_url = self._resolve_url.execute(args.code)
            except CodeNotFoundError as e:
                print(f"コードが見つかりません: {_printable(str(e))}", file=sys.stderr)
                return 1
            except UrlTamperedError as e:
                print(f"保存先の URL が書き換えられています: {_printable(str(e))}", file=sys.stderr)
                return 1
            except UrlRepositoryError as e:
                print(f"保存先のファイルを読めません: {_printable(str(e))}", file=sys.stderr)
                return 1
            print(f"{resolved_url}")
            return 0

    def _build_parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="shortener", description="URLを短縮するCLI")
        subparsers = parser.add_subparsers(dest="command", required=True)
        shorten = subparsers.add_parser("shorten", help="URLを短くするコマンド")
        shorten.add_argument("url", help="短縮するURL")
        resolve = subparsers.add_parser("resolve", help="コードからURLを引く")
        resolve.add_argument("code", help="URLを引くためのコード")
        return parser


def _printable(text: str) -> str:
    """表示できない文字を \\x1b のような書き方に変え、端末に命令として読ませない"""
    return "".join(
        char if char.isprintable() else char.encode("unicode_escape").decode("ascii")
        for char in text
    )
