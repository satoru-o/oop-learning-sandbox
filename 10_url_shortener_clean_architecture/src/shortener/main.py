import os
import sys

from shortener.adapters import HashCodeGenerator, InMemoryUrlRepository
from shortener.cli import Cli
from shortener.usecases import ResolveUrl, ShortenUrl

SHORTENER_SALT = os.getenv("SHORTENER_SALT")


def create_cli() -> Cli:
    if not SHORTENER_SALT:
        raise ValueError("環境変数 SHORTENER_SALT が存在しません")
    repository = InMemoryUrlRepository()
    return Cli(
        shorten_url=ShortenUrl(generator=HashCodeGenerator(
            salt=SHORTENER_SALT), repository=repository),
        resolve_url=ResolveUrl(repository=repository)
    )


if __name__ == "__main__":
    try:
        cli = create_cli()
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    sys.exit(cli.run(sys.argv[1:]))
