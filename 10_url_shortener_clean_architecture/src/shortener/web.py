import string
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlsplit

from shortener.domain import (
    CodeCollisionError,
    CodeNotFoundError,
    InvalidUrlError,
    UrlTamperedError,
)
from shortener.usecases import ResolveUrl, ShortenUrl, UrlRepositoryError

MAX_BODY_BYTES = 4096


class ShortenerHttpServer(ThreadingHTTPServer):
    # ハンドラーはリクエストごとに http.server が作るので、ユースケースはサーバーに持たせる
    def __init__(
        self,
        server_address: tuple[str, int],
        shorten_url: ShortenUrl,
        resolve_url: ResolveUrl,
    ):
        self.shorten_url = shorten_url
        self.resolve_url = resolve_url
        super().__init__(server_address, ShortenerRequestHandler)


class ShortenerRequestHandler(BaseHTTPRequestHandler):
    server: ShortenerHttpServer

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/shorten":
            self._send_text(HTTPStatus.NOT_FOUND, "見つかりません")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_text(HTTPStatus.LENGTH_REQUIRED, "Content-Length が必要です")
            return
        # 大きな本文を読み込ませてメモリを使い切らせないよう、読む前に断る
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_text(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "本文が大きすぎます")
            return
        try:
            url = self.rfile.read(length).decode("utf-8").strip()
        except UnicodeDecodeError:
            self._send_text(HTTPStatus.BAD_REQUEST, "本文を UTF-8 として読めません")
            return

        try:
            code = self.server.shorten_url.execute(url)
        except InvalidUrlError:
            self._send_text(HTTPStatus.BAD_REQUEST, "不正な URL です")
            return
        except CodeCollisionError:
            self._send_text(HTTPStatus.CONFLICT, "コードがほかの URL と重なりました")
            return
        except UrlRepositoryError:
            self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, "保存先のファイルを読めません")
            return
        self._send_text(HTTPStatus.CREATED, code)

    def do_GET(self) -> None:
        code = urlsplit(self.path).path.removeprefix("/")
        if not code or "/" in code:
            self._send_text(HTTPStatus.NOT_FOUND, "見つかりません")
            return

        try:
            url = self.server.resolve_url.execute(code)
        except CodeNotFoundError:
            self._send_text(HTTPStatus.NOT_FOUND, "コードが見つかりません")
            return
        except UrlTamperedError:
            self._send_text(
                HTTPStatus.INTERNAL_SERVER_ERROR, "保存先の URL が書き換えられています"
            )
            return
        except UrlRepositoryError:
            self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, "保存先のファイルを読めません")
            return
        self.send_response(HTTPStatus.FOUND)
        # send_header は latin-1 で bytes にする。空白と ASCII 以外の文字はパーセントエンコードする
        self.send_header("Location", quote(url, safe=string.punctuation))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_text(self, status: HTTPStatus, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
