import os
import sys

from shortener.adapters import HashCodeGenerator, JsonFileUrlRepository
from shortener.cli import Cli
from shortener.usecases import ResolveUrl, ShortenUrl

SHORTENER_SALT = os.getenv("SHORTENER_SALT")
SHORTENER_DATA_FILE = os.getenv("SHORTENER_DATA_FILE")


def create_cli() -> Cli:
    if not SHORTENER_SALT:
        raise ValueError("環境変数 SHORTENER_SALT が存在しません")
    if not SHORTENER_DATA_FILE:
        raise ValueError("環境変数 SHORTENER_DATA_FILE が存在しません")

    generator = HashCodeGenerator(salt=SHORTENER_SALT)
    repository = JsonFileUrlRepository(path=SHORTENER_DATA_FILE)
    return Cli(
        shorten_url=ShortenUrl(generator=generator, repository=repository),
        resolve_url=ResolveUrl(generator=generator, repository=repository)
    )


if __name__ == "__main__":
    try:
        cli = create_cli()
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    sys.exit(cli.run(sys.argv[1:]))
