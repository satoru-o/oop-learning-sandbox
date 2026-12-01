---
id: "0004"
title: 保存先にないコードは CodeNotFoundError にし、None を例外に変えるのは ResolveUrl
status: accepted
date: 2026-11-30
layer: usecases
decision: UrlRepository.find は見つからないとき None を返し、ResolveUrl.execute がそれを domain の CodeNotFoundError に変えて投げる。例外のメッセージには渡されたコードを入れる
related:
  - src/shortener/domain.py
  - src/shortener/usecases.py
  - tests/test_usecases_ca.py
  - "0003"
supersedes:
superseded_by:
---

# 0004 保存先にないコードは `CodeNotFoundError` にし、`None` を例外に変えるのは `ResolveUrl`

## 背景

`ResolveUrl.execute(code)` は、`UrlRepository.find(code)` で保存先を見に行き、元の URL を返す。
保存先にないコードを渡されると、`InMemoryUrlRepository.find` は `dict.get` の戻り値の `None` を返す。
このとき `ResolveUrl.execute` が何を返すか（または投げるか）と、その仕事をだれが受け持つかを決める必要があった（T5）。

## 決定

- 見つからないときは例外を投げる。`ResolveUrl.execute` の戻り値は `str` だけにし、`None` は返さない
- 例外クラスは `CodeNotFoundError` とし、domain の `domain.py` に `InvalidUrlError` と並べて置く
- `UrlRepository.find` は `str | None` を返すままにする。`None` を例外に変えるのは `ResolveUrl.execute`
- 見つからないことは `if url is None:` で確かめる。`find` が「見つからない」を表すのに使う `None` だけを確かめる
- 例外のメッセージには、渡されたコードを入れる（`CodeNotFoundError(code)`）

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `ResolveUrl.execute` が `None` を返す | 呼ぶ側（T9 の CLI）が毎回 `None` を確かめる必要がある。確かめ忘れると、画面に `None` と表示される |
| 保存先の `find` が例外を投げる | 保存先を作るたびに（メモリ版・JSON ファイル版）同じ例外処理を書くことになる |
| 例外クラスを `usecases.py` に置く | 不正な URL の `InvalidUrlError` は domain にある。CLI が受け止める例外の置き場所を domain の1か所にそろえるため、domain に置いた |
| 見つからないことを `if not url:` で確かめる | 空文字列 `""` も「見つからない」扱いになり、`find` の約束（見つからないときは `None`）と食い違う |

## 結果

- `ResolveUrl.execute` の戻り値の型注釈は `str` になった
- T9 の CLI は、`CodeNotFoundError` を `except` して、メッセージと終了コードに変える。メッセージにコードが入っているので、エラー表示に使える
- 保存先を JSON ファイル版に替えても、`find` が `None` を返すように作れば、`ResolveUrl` は変わらない
