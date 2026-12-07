---
id: "0016"
title: 保存先を読めないことは usecases の UrlRepositoryError で表し、Cli が終了コード 1 に変える
status: accepted
date: 2026-12-07
layer: usecases
decision: usecases.py に UrlRepositoryError を UrlRepository（Protocol）と並べて置く。JsonFileUrlRepository._load は ValueError（JSONDecodeError・UnicodeDecodeError）と、dict でない・キーか値が str でない中身を UrlRepositoryError に変える。Cli.run は shorten と resolve でこれを受け、「保存先のファイルを読めません」を標準エラー出力に出して 1 を返す。壊れたファイルは直さず、上書きもしない
related:
  - src/shortener/usecases.py
  - src/shortener/adapters.py
  - src/shortener/cli.py
  - tests/test_adapters_ca.py
  - tests/test_cli_ca.py
  - "0003"
  - "0004"
  - "0012"
supersedes:
superseded_by:
---

# 0016 保存先を読めないことは usecases の `UrlRepositoryError` で表し、`Cli` が終了コード 1 に変える

## 背景

`urls.json` の中身が `{"abc` だと、`resolve` が `json.decoder.JSONDecodeError` のトレースバックを出していた（T10 で見つけ、T18 に積んだ）。
T18 で調べると、ほかにも次の壊れ方があった。

| 中身 | 起きていたこと |
| --- | --- |
| `{"abc` | `json.JSONDecodeError` |
| `b"\xff"` | `UnicodeDecodeError` |
| `[]` | `find` の `.get` で `AttributeError` |
| `{"abc123": 1}` | `resolve abc123` が `1` を出す |

## 決定

- usecases の `usecases.py` に `UrlRepositoryError` を足し、`UrlRepository`（Protocol）と並べて置く。「保存先を読めないときはこれを投げる」も、保存先の約束に入れる
- `JsonFileUrlRepository._load` は `ValueError` を `except` して `UrlRepositoryError` に変える。メッセージにはファイルのパスと理由を入れる
- `json.load` のあと、`dict` であることと、キーと値がどれも `str` であることを確かめる。違えば `UrlRepositoryError`
- `Cli.run` は `shorten` と `resolve` で `UrlRepositoryError` を `except` し、`保存先のファイルを読めません: <パス>（<理由>）` を標準エラー出力に出して 1 を返す
- 壊れたファイルは直さず、消さず、上書きしない。`save` も `_load` から始まるので、書く前に止まる

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| 例外を domain の `domain.py` に、`InvalidUrlError`・`CodeNotFoundError` と並べて置く | domain の例外は、利用者が渡した URL やコードについての決まり。ファイルが壊れたことは、保存先の都合で起きる |
| 例外を adapters の `adapters.py` に置く | `Cli` が `except` するには、`Cli` が保存先の実装のファイルを import することになる。`Cli` は usecases と domain だけを知っている（0008） |
| `json.JSONDecodeError` をそのまま `Cli` で `except` する | `Cli` が「保存先は JSON ファイル」と知ることになる。保存先を替えると `Cli` も変わる |
| 壊れていたら `{}` から始め直す | 次の `save` で、手で直せば戻せたはずの中身が消える |
| main の `__main__` で `Exception` をまとめて `except` する | 想定していない失敗まで同じメッセージに隠れ、原因を探せなくなる |

## 結果

- 中身 `{"abc` で `resolve` を打つと、`保存先のファイルを読めません: .../urls.json（Unterminated string starting at: line 1 column 2 (char 1)）` が出て終了コード 1 になった
- 中身 `[]` で `shorten` を打つと、同じく終了コード 1 になり、ファイルは `[]` のまま残った
- `UrlRepository` を満たす保存先を新しく作るときは、読めない失敗を `UrlRepositoryError` に変える必要がある
- `InMemoryUrlRepository` は読み込みで失敗しないので、`UrlRepositoryError` を投げない
