import pytest
from shortener.domain import InvalidUrlError, Url


def test_httpsのURLからUrlを作れる():
    url = Url("https://example.com")
    assert url.value == "https://example.com"


def test_httpでもhttpsでもないURLは受け付けない():
    with pytest.raises(InvalidUrlError, match="ftp://example.com"):
        Url("ftp://example.com")


def test_ホスト名がないURLは受け付けない():
    with pytest.raises(InvalidUrlError, match="https://"):
        Url("https://")


def test_Urlは作ったあと書き換えられない():
    url = Url("https://example.com")
    with pytest.raises(AttributeError):
        url.value = "ftp://example.com"


def test_同じURLのUrlは等しい():
    assert Url("https://example.com") == Url("https://example.com")


@pytest.mark.parametrize(
    "value",
    [
        "https://example.com/a\x1b]0;hacked\x07b",  # ESC：端末が命令として読む
        "https://example.com/a\nb",  # 改行：出力が2行になる
        "https://example.com/a\r\nSet-Cookie: x=1",  # CRLF：HTTP のヘッダーが切れる
        "https://example.com/a\x7fb",  # DEL
        "https://example.com/a\u2028b",  # 行区切り：改行として扱う部品がある
        "https://example.com/a\u202eb",  # 文字の向きを右から左に変える
    ],
)
def test_表示できない文字の入ったURLは受け付けない(value):
    with pytest.raises(InvalidUrlError):
        Url(value)


def test_日本語の入ったURLは受け付ける():
    url = Url("https://例え.jp/パス")
    assert url.value == "https://例え.jp/パス"
