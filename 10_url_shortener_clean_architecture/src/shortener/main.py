import os
import sys

from shortener.adapters import HashCodeGenerator, JsonFileUrlRepository
from shortener.cli import Cli
from shortener.usecases import ResolveUrl, ShortenUrl
from shortener.web import ShortenerHttpServer

SHORTENER_SALT = os.getenv("SHORTENER_SALT")
SHORTENER_DATA_FILE = os.getenv("SHORTENER_DATA_FILE")
SHORTENER_PORT = os.getenv("SHORTENER_PORT", "8000")
# 同じマシンの外からは使わせない。外に出すときは、前にリバースプロキシを置く
SHORTENER_HOST = "127.0.0.1"


def create_usecases() -> tuple[ShortenUrl, ResolveUrl]:
    if not SHORTENER_SALT:
        raise ValueError("環境変数 SHORTENER_SALT が存在しません")
    if not SHORTENER_DATA_FILE:
        raise ValueError("環境変数 SHORTENER_DATA_FILE が存在しません")

    generator = HashCodeGenerator(salt=SHORTENER_SALT)
    repository = JsonFileUrlRepository(path=SHORTENER_DATA_FILE)
    return (
        ShortenUrl(generator=generator, repository=repository),
        ResolveUrl(generator=generator, repository=repository),
    )


def create_cli() -> Cli:
    shorten_url, resolve_url = create_usecases()
    return Cli(shorten_url=shorten_url, resolve_url=resolve_url)


def create_server() -> ShortenerHttpServer:
    if not SHORTENER_PORT.isdecimal():
        raise ValueError(f"環境変数 SHORTENER_PORT が数字ではありません: {SHORTENER_PORT!r}")
    shorten_url, resolve_url = create_usecases()
    return ShortenerHttpServer(
        (SHORTENER_HOST, int(SHORTENER_PORT)), shorten_url=shorten_url, resolve_url=resolve_url
    )


if __name__ == "__main__":
    try:
        cli = create_cli()
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    sys.exit(cli.run(sys.argv[1:]))
