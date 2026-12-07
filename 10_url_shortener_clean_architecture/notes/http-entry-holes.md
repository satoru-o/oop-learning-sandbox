---
title: HTTP の入口で入力が流れ着く先と、http.server の動き
date: 2026-12-07
topic: security
summary: "HTTP の入口では、POST の本文が urls.json へ、GET のパスが Location ヘッダーへ、リクエストの1行目がログへ流れる。http.server の send_header は値を確かめずに latin-1 で bytes にするので、改行はヘッダーを切り、日本語は UnicodeEncodeError になる。log_message は制御文字を書き換えて出す。Content-Length は上限を決めて読む前に確かめ、負の値も断る。127.0.0.1 だけで待ち受ける"
related:
  - src/shortener/web.py
  - src/shortener/main.py
  - tests/test_web_ca.py
  - adr/0022-http-entry-with-http-server.md
  - notes/injection-through-input.md
---

# HTTP の入口で入力が流れ着く先と、`http.server` の動き

T11 で `http.server` の HTTP の入口を作った。
打ち合わせで、送られてくるものがどこへ流れるかを追い、Python 3.11.13 の `http.server` のコードを読んで確かめた。

## 1. 入力が流れ着く先

| 送られてくるもの | 流れ着く先 | 穴になりうること |
| --- | --- | --- |
| `POST /shorten` の本文 | `ShortenUrl` → `Url` の検査 → `urls.json` | 大きな本文でメモリを使い切らせる |
| `GET /<コード>` のパス | `ResolveUrl` → `Location` ヘッダー → ブラウザー | URL の改行でヘッダーを足される |
| リクエストの1行目 | `http.server` のログ（標準エラー出力） | 制御文字で端末に命令を送られる |

## 2. `send_header` は値を確かめない

```python
def send_header(self, keyword, value):
    ...
    self._headers_buffer.append(
        ("%s: %s\r\n" % (keyword, value)).encode('latin-1', 'strict'))
```

値に `\r\n` が入っていると、その位置でヘッダーの行が終わり、うしろが別のヘッダーとして送られる。
`https://example.com/a\r\nSet-Cookie: x=1` を `Location` に入れると、`Set-Cookie: x=1` というヘッダーが足される。

T13 で `Url` が `isprintable()` でない文字を断るので、`POST` からは改行が入らない。
テストでは、この URL を `POST` すると `400` になり、`Set-Cookie` が返らないことを確かめた。
`urls.json` を書き換えて入れた改行は、T16 で `ResolveUrl` が見つける。

`.encode('latin-1', 'strict')` なので、日本語の入った値は `UnicodeEncodeError` になる。
`Location` には、`quote(url, safe=string.punctuation)` で、空白と ASCII 以外の文字だけをパーセントエンコードして入れる。

```
https://example.com/パス?q=あ b
→ https://example.com/%E3%83%91%E3%82%B9?q=%E3%81%82%20b
```

`string.punctuation` には `%` も入っているので、もうパーセントエンコードしてある部分は二重にならない。

## 3. `log_message` は制御文字を書き換える

```python
def log_message(self, format, *args):
    """...
    Unicode control characters are replaced with escaped hex
    before writing the output to stderr.
    """
    message = format % args
    sys.stderr.write("%s - - [%s] %s\n" % (..., message.translate(self._control_char_table)))
```

リクエストの1行目に ESC を入れても、ログには `\x1b` と書かれる。
T13 で `Cli` に足した `_printable` と同じことを、`http.server` がやっている。

## 4. 本文の大きさは、読む前に確かめる

`self.rfile.read(length)` は、`length` バイトを読み終えるまで待ち、その分のメモリを取る。
`Content-Length: 1000000000` を送られると、1GB を取ろうとする。
`Content-Length` を見て、4096 より大きければ読まずに `413` を返す。

Green を書いているときに気づいたこと：`Content-Length: -1` だと、`self.rfile.read(-1)` は接続が切れるまで読み続ける。
負の値も `413` にした。

## 5. どこで待ち受けるか

`create_server()` は `127.0.0.1` で待ち受ける。
`ss -ltn` で見ると `127.0.0.1:18765` だけで、同じマシンの外からはつながらない。

`0.0.0.0` にすると、同じネットワークのだれからでも短縮と転送ができる。
このサーバーには TLS も認証も回数の制限もないので、外に出すときは前にリバースプロキシ（nginx など）を置き、そちらで受ける。

## 6. 扱っていないこと

- 短縮 URL を使ったフィッシング：だれかが悪いサイトを短縮して配ると、短縮 URL を見ただけでは行き先がわからない。短縮 URL のサービスがもともと持つ性質
- リクエストの回数の制限：たくさんの `POST` で `urls.json` を大きくされる
- TLS と認証
