import http.client
import threading

import pytest
from shortener.adapters import InMemoryUrlRepository
from shortener.usecases import ResolveUrl, ShortenUrl, UrlRepositoryError
from shortener.web import ShortenerHttpServer


class FixedCodeGenerator:
    """いつも同じコードを返す、テスト用のコード生成器"""

    def __init__(self, code: str):
        self.code = code

    def generate(self, url: str) -> str:
        return self.code


class BrokenUrlRepository:
    """どのメソッドを呼んでも、読めなかったことを表す例外を投げる、テスト用の保存先"""

    def save(self, code: str, url: str) -> None:
        raise UrlRepositoryError("urls.json")

    def find(self, code: str) -> str | None:
        raise UrlRepositoryError("urls.json")

    def find_code(self, url: str) -> str | None:
        raise UrlRepositoryError("urls.json")


def start_server(repository) -> ShortenerHttpServer:
    """serve の代わりに組み立て、空いているポートで待ち受けるサーバーを別のスレッドで動かす"""
    generator = FixedCodeGenerator("abc123")
    server = ShortenerHttpServer(
        ("127.0.0.1", 0),
        shorten_url=ShortenUrl(generator=generator, repository=repository),
        resolve_url=ResolveUrl(generator=generator, repository=repository),
    )
    # shutdown は serve_forever が poll_interval ごとに見に来るまで待つ。短くしてテストを速くする
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    return server


@pytest.fixture
def repository():
    return InMemoryUrlRepository()


@pytest.fixture
def connection(repository):
    server = start_server(repository)
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    yield connection
    connection.close()
    server.shutdown()
    server.server_close()


def post(connection, path: str, body: bytes) -> http.client.HTTPResponse:
    connection.request("POST", path, body=body)
    response = connection.getresponse()
    response.read()
    return response


def get(connection, path: str) -> http.client.HTTPResponse:
    connection.request("GET", path)
    response = connection.getresponse()
    response.read()
    return response


def test_POSTでURLを送ると201とコードを返す(connection):
    connection.request("POST", "/shorten", body=b"https://example.com/very/long/path")
    response = connection.getresponse()
    assert response.status == 201
    assert response.read() == b"abc123"


def test_本文の前後の改行は落として短縮する(connection, repository):
    assert post(connection, "/shorten", b"https://example.com/very/long/path\n").status == 201
    assert repository.find("abc123") == "https://example.com/very/long/path"


def test_短縮したコードをGETすると302とLocationに元のURLを返す(connection):
    post(connection, "/shorten", b"https://example.com/very/long/path")
    response = get(connection, "/abc123")
    assert response.status == 302
    assert response.getheader("Location") == "https://example.com/very/long/path"


def test_保存先にないコードをGETすると404を返す(connection):
    assert get(connection, "/nothing").status == 404


def test_不正なURLをPOSTすると400を返す(connection):
    assert post(connection, "/shorten", b"ftp://example.com").status == 400


def test_改行でヘッダーを足そうとするURLをPOSTすると400を返しSetCookieは返らない(connection):
    response = post(connection, "/shorten", b"https://example.com/a\r\nSet-Cookie: x=1")
    assert response.status == 400
    assert response.getheader("Set-Cookie") is None


def test_日本語の入ったURLはLocationにパーセントエンコードして入れる(connection):
    post(connection, "/shorten", "https://example.com/パス".encode())
    response = get(connection, "/abc123")
    assert response.getheader("Location") == "https://example.com/%E3%83%91%E3%82%B9"


def test_4096バイトより大きい本文は413を返す(connection, repository):
    body = b"https://example.com/" + b"a" * 4096
    assert post(connection, "/shorten", body).status == 413
    assert repository.find("abc123") is None


def test_ContentLengthがないPOSTは411を返す(connection):
    connection.putrequest("POST", "/shorten")
    connection.endheaders()
    response = connection.getresponse()
    response.read()
    assert response.status == 411


def test_UTF8として読めない本文は400を返す(connection):
    assert post(connection, "/shorten", b"https://example.com/\xff").status == 400


def test_コードがほかのURLと重なると409を返す(connection):
    post(connection, "/shorten", b"https://example.com/very/long/path")
    assert post(connection, "/shorten", b"https://example.com/another/path").status == 409


def test_保存先のURLが書き換えられていたら500を返しLocationは返らない(connection, repository):
    repository.save("xyz789", "https://evil.example.com")
    response = get(connection, "/xyz789")
    assert response.status == 500
    assert response.getheader("Location") is None


def test_保存先を読めないと500を返す():
    server = start_server(BrokenUrlRepository())
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    try:
        assert post(connection, "/shorten", b"https://example.com/very/long/path").status == 500
        assert get(connection, "/abc123").status == 500
    finally:
        connection.close()
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(
    ("method", "path"), [("POST", "/"), ("POST", "/abc123"), ("GET", "/"), ("GET", "/a/b")]
)
def test_ほかのパスは404を返す(connection, method, path):
    connection.request(method, path, body=b"https://example.com" if method == "POST" else None)
    response = connection.getresponse()
    response.read()
    assert response.status == 404
