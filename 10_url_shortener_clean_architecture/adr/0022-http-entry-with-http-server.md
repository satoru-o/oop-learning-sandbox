---
id: "0022"
title: HTTP の入口は http.server で作り、ユースケースはサーバーに持たせ、127.0.0.1 だけで待ち受ける
status: accepted
date: 2026-12-07
layer: adapters
decision: web.py の ShortenerHttpServer（ThreadingHTTPServer）が __init__ で ShortenUrl と ResolveUrl を受け取り、ShortenerRequestHandler が self.server から呼ぶ。POST /shorten は本文 4096 バイトまでの UTF-8 の URL を受けて 201 とコードを返し、GET /<コード> は 302 と Location を返す。例外は 400 / 404 / 409 / 411 / 413 / 500 に変え、本文には決まった文言だけを入れる。Location は quote(url, safe=string.punctuation)。main の create_usecases() を create_cli() と create_server() が使い、python -m shortener.serve で 127.0.0.1:SHORTENER_PORT に待ち受ける
related:
  - src/shortener/web.py
  - src/shortener/main.py
  - src/shortener/serve.py
  - tests/test_web_ca.py
  - notes/http-entry-holes.md
  - notes/injection-through-input.md
  - "0008"
  - "0018"
  - "0021"
supersedes:
superseded_by:
---

# 0022 HTTP の入口は `http.server` で作り、ユースケースはサーバーに持たせ、`127.0.0.1` だけで待ち受ける

## 背景

README の要求5は「入口を CLI に加えて HTTP（`http.server`）でも使える」。
章のねらいの「外側（入口）を差し替えても、内側のコードが変わらない」を、入口をもう1つ足して確かめる。

## 決定

- adapters に `web.py` を作る。`http.py` にすると、標準ライブラリの `http` と同じ名前で紛らわしい
- `ShortenerHttpServer` は `ThreadingHTTPServer` を継承し、`__init__` で `ShortenUrl` と `ResolveUrl` を受け取って持つ。`ShortenerRequestHandler` は、`self.server.shorten_url` と `self.server.resolve_url` を呼ぶ。ハンドラーはリクエストごとに `http.server` が作るので、ハンドラーの `__init__` には渡せない
- `POST /shorten`：本文の URL を短縮し、`201` と本文にコードを返す
  - `Content-Length` がないか数字でなければ `411`。負か 4096 より大きければ、読まずに `413`
  - 本文は UTF-8 として読み、前後の空白と改行を `strip()` で落とす。読めなければ `400`
  - `InvalidUrlError` は `400`、`CodeCollisionError` は `409`、`UrlRepositoryError` は `500`
- `GET /<コード>`：`302` と `Location` に元の URL を返す
  - `CodeNotFoundError` は `404`、`UrlTamperedError` と `UrlRepositoryError` は `500`。`500` のときは `Location` を返さない
  - `Location` には `quote(url, safe=string.punctuation)` で、空白と ASCII 以外の文字だけをパーセントエンコードして入れる
- ほかのパスは `404`。応答の本文は `text/plain; charset=utf-8` で、利用者が送った文字列は入れない
- main の `create_usecases()` で組み立てをまとめ、`create_cli()` と `create_server()` が使う。`create_server()` は `127.0.0.1` と環境変数 `SHORTENER_PORT`（なければ `8000`）で待ち受ける
- 起動は `python -m shortener.serve`

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `wsgiref` で WSGI のアプリにする | 要求5が `http.server` と決めている |
| ハンドラーのクラスを、ユースケースを閉じ込めた関数で作る（`make_handler(shorten_url, resolve_url)`） | 呼ぶたびに新しいクラスができ、読みにくい。サーバーに持たせれば `Cli` と同じく `__init__` で受け取る形になる（0008） |
| `Cli` に `serve` サブコマンドを足す | `Cli` が HTTP の入口を知ることになる。2つの入口は並んでいて、どちらもユースケースだけを知っている |
| `0.0.0.0` で待ち受ける | 同じネットワークのだれからでも短縮と転送ができてしまう。TLS も認証もないので、外に出すときは前にリバースプロキシを置く |
| 本文の大きさを制限しない | `Content-Length: 1000000000` を送られると、`rfile.read` がその分のメモリを取ろうとする |
| `Location` に URL をそのまま入れる | `send_header` は値を `latin-1` で bytes にするので、日本語の入った URL は `UnicodeEncodeError` になる |
| エラーの本文に、送られた URL やコードを入れる | 本文は `text/plain` だが、送られた文字列をそのまま返す経路は作らないでおく |

## 結果

- `usecases.py` と `domain.py` は変えずに、入口を足せた
- curl で、`POST /shorten` → `201`、`GET /<コード>` → `302` と `Location`、改行でヘッダーを足そうとする URL → `400`、5000 バイトの本文 → `413` を確かめた
- `send_header` は値を確かめないので、`Location` に改行が届けばヘッダーが切れる。`Url` が改行を断り（0018）、書き換えは `ResolveUrl` が見つける（0019）ので、`Location` には届かない
- リクエストごとにスレッドで動くので、`save` は同時に呼ばれる。`.lock` のロック（0021）で守っている
- テストは、空いているポート（`("127.0.0.1", 0)`）でサーバーを別のスレッドに動かし、`http.client` で叩く。`serve_forever` の `poll_interval` を `0.01` にしないと、`shutdown` のたびに 0.5 秒待つ
- 短縮 URL を使ったフィッシング、リクエストの回数の制限、TLS、認証は扱っていない
