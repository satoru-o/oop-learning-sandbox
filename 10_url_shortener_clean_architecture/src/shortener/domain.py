from dataclasses import dataclass
from urllib.parse import urlsplit


class InvalidUrlError(Exception):
    """不正なURLエラー"""


class CodeNotFoundError(Exception):
    """存在しないコードエラー"""


class UrlTamperedError(Exception):
    """保存先の URL がコードと合わない（書き換えられた）エラー"""


class CodeCollisionError(Exception):
    """作ったコードが、違う URL ですでに使われているエラー"""


@dataclass(frozen=True)
class Url:
    value: str

    def __post_init__(self):
        # ESC や改行は、端末や HTTP のヘッダーで命令や区切りとして読まれる
        if not self.value.isprintable():
            raise InvalidUrlError(self.value)
        parts = urlsplit(self.value)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise InvalidUrlError(self.value)
