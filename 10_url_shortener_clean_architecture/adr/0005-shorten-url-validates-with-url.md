---
id: "0005"
title: ShortenUrl は URL を str で受け取り、中で Url を作って検査する
status: accepted
date: 2026-11-30
layer: usecases
decision: ShortenUrl.execute の引数は str のままにし、中で domain の Url を作って検査する。InvalidUrlError は受け止めずに外へ通し、保存先には検査を通った Url の value（str）を書き留める
related:
  - src/shortener/usecases.py
  - src/shortener/domain.py
  - tests/test_usecases_ca.py
  - "0001"
  - "0002"
  - "0004"
supersedes:
superseded_by:
---

# 0005 `ShortenUrl` は URL を `str` で受け取り、中で `Url` を作って検査する

## 背景

domain の `Url` は、http/https でないときやホスト名がないときに `InvalidUrlError` を投げる（0002）。
要求4「不正な URL は受け付けない」を満たすには、短縮する前にこの検査を通す必要がある。
だれが `Url` を作るか、`ShortenUrl.execute` が何を受け取るか、保存先に何を書き留めるかを決める必要があった（T6）。

## 決定

- `ShortenUrl.execute` の引数は `str` のままにする。`ShortenUrl.execute` が中で `Url(url)` を作り、検査する
- `ShortenUrl` は `InvalidUrlError` を受け止めず、そのまま外へ通す
- 検査は、コードを作る前・保存する前に行う。不正な URL ではコードを作らず、保存もしない
- 保存先には、検査を通った `Url` の `value`（`str`）を書き留める。`UrlRepository.save(code, url: str)` の約束は変えない

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| CLI が `Url` を作り、`ShortenUrl.execute(url: Url)` に渡す | 入口（CLI、T11 の HTTP）ごとに `Url` を作る処理を書くことになる。作り忘れた入口があっても、`ShortenUrl` は検査を保証できない |
| 保存先に `Url` を渡す | `UrlRepository.save` の約束が変わり、保存先が domain の `Url` を知ることになる。`ResolveUrl.execute` の戻り値 `str` ともそろわなくなる |
| `ShortenUrl` が `InvalidUrlError` を受け止め、usecases の別の例外に変える | 新しい情報が何も足されない。0004 の `CodeNotFoundError` と同じく、CLI は domain の例外を `except` すればよい |

## 結果

- CLI は domain の `Url` を作らなくてよい。`ShortenUrl.execute` に文字列を渡し、`InvalidUrlError` を `except` するだけになる
- `ShortenUrl.execute` は `valid_url = Url(url)` で検査し、`save(code, valid_url.value)` で保存する。検査を通った値を保存していると読める
- `Url(url)` の行には「不正な URL なら `InvalidUrlError` を投げる」とコメントを書いた。この行が検査を兼ねていることは、`Url` の中身を見ないとわからないため
