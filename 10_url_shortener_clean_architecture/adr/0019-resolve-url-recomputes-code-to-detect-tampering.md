---
id: "0019"
title: ResolveUrl は URL からコードを計算し直し、合わなければ UrlTamperedError を投げる
status: accepted
date: 2026-12-07
layer: usecases
decision: ResolveUrl は __init__ でキーワード引数 generator（CodeGenerator）を受け取る。execute は find で引いた URL を generate に渡し、結果が引いたコードと合わなければ domain の UrlTamperedError(code) を投げる。Cli は書き換えられた URL を出さず、コードだけをメッセージに入れて 1 を返す。ShortenUrl は変えない。ソルトを替えたら urls.json を作り直す
related:
  - src/shortener/domain.py
  - src/shortener/usecases.py
  - src/shortener/cli.py
  - src/shortener/main.py
  - tests/test_usecases_ca.py
  - tests/test_cli_ca.py
  - notes/json-file-holes.md
  - "0004"
  - "0011"
  - "0017"
supersedes:
superseded_by:
---

# 0019 `ResolveUrl` は URL からコードを計算し直し、合わなければ `UrlTamperedError` を投げる

## 背景

T15 で `urls.json` を `600` にし、ほかの利用者は書き換えられなくなった。
持ち主本人と root は、まだ書き換えられる。
書き換えると、`Url` の検査を通っていない文字列や、別のサイトの URL を `resolve` から出せる。

コードは、ソルトを鍵にした URL の HMAC から作っている（0011）。
T10 の打ち合わせで、ユーザーが「`resolve` のときに計算し直せば、書き換えを見つけられる」と気づき、T16 に積んだ（`notes/json-file-holes.md` の3節）。

## 決定

- domain の `domain.py` に `UrlTamperedError` を、`CodeNotFoundError` と並べて置く
- `ResolveUrl.__init__` は、`ShortenUrl` と同じくキーワード引数 `generator`（`CodeGenerator`）を受け取る
- `ResolveUrl.execute` は、`find` で引いた URL を `generate` に渡し、結果が引いたコードと合わなければ `UrlTamperedError(code)` を投げる
- `Cli.run` は `保存先の URL が書き換えられています: <コード>` を標準エラー出力に出して 1 を返す。書き換えられた URL は、標準出力にも標準エラー出力にも出さない
- main は `HashCodeGenerator` を1つ作り、`ShortenUrl` と `ResolveUrl` に同じものを渡す
- `ShortenUrl` は変えない
- ソルトを替えると、前のコードはどれも計算と合わなくなる。ソルトを替えるときは `urls.json` を作り直す（README に書いた）

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| 例外を usecases に、`UrlRepositoryError`（0016）と並べて置く | 「コードは URL から作ったものと合う」はコードと URL の組についての決まりで、保存先の作り方には関係ない。`CodeNotFoundError` と同じく `ResolveUrl` が投げる |
| `JsonFileUrlRepository.find` で確かめる | 保存先がコード生成器とソルトを知ることになる。`InMemoryUrlRepository` にも同じ処理が要る |
| 合わないときに `CodeNotFoundError` を投げる | 利用者は「コードを打ち間違えた」と思う。ファイルが書き換えられたことに気づけない |
| `ShortenUrl` でも、`find_code` で見つかったコードを計算し直す | 見つかったコードを返す前に止めても、書き換えを見つける場所が増えるだけで、`resolve` で止まることは変わらない。T16 は `resolve` の出力を守るチケットなので、`ShortenUrl` は変えない |
| ファイル全体に HMAC の署名を付ける | 1件ごとのコードがもう HMAC なので、新しい仕組みを足さなくても見つけられる |

## 結果

- `urls.json` の URL を `https://evil.example.com` に書き換えると、`resolve` は終了コード 1 になり、書き換えられた URL は出なかった
- `SHORTENER_SALT` だけを替えて `resolve` しても、同じメッセージで終了コード 1 になった
- 見つけられるのは、ソルトを知らない人の書き換えだけ。`.env` を読める人は、合うコードを計算できる。`.env` は `.gitignore` に入れて `600` にしてある（0014）
- コードと URL の組をまるごと消す書き換えは、`CodeNotFoundError` になる
- `resolve` のたびに HMAC を1回計算する。1回の計算はとても速いので、問題にしない
- `ResolveUrl` の呼び出しすべてに `generator=` を足した。`tests/test_cli_ca.py` は、保存先を受け取って組み立てる `make_cli_with(repository)` にまとめた
