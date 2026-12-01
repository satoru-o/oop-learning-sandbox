---
id: "0003"
title: 保存先とコード生成器の Protocol は、使う側の usecases に置く
status: accepted
date: 2026-11-28
layer: usecases
decision: UrlRepository と CodeGenerator の Protocol は usecases.py に置き、adapters の具象クラスは Protocol を継承せずメソッドの形だけを合わせる
related:
  - src/shortener/usecases.py
  - src/shortener/adapters.py
  - notes/clean-architecture-layers.md
  - DESIGN.md
supersedes:
superseded_by:
---

# 0003 保存先とコード生成器の Protocol は、使う側の usecases に置く

## 背景

`ShortenUrl` は、コードを作るためにコード生成器を、コードと URL を書き留めるために保存先を使う。
本物の保存先 `InMemoryUrlRepository` は adapters の `adapters.py` にある。
依存のルールでは、usecases の `usecases.py` は adapters を import できない。
それでも `ShortenUrl.__init__` の引数 `repository` と `generator` には、何を渡せばよいかを表す型を書きたい。
その型（約束ごと）をどのファイルに置くかを決める必要があった。

## 決定

保存先の約束ごと `UrlRepository` と、コード生成器の約束ごと `CodeGenerator` は、`typing.Protocol` で書き、使う側の `usecases.py` に置く。

- `ShortenUrl` と `ResolveUrl` は、引数の型に `UrlRepository` と `CodeGenerator` だけを書く。adapters のクラス名は1つも書かない
- adapters の具象クラス（`InMemoryUrlRepository` など）は、Protocol を継承しない。メソッドの名前・引数・戻り値の型を合わせるだけで約束を満たす
- 約束ごとにメソッドを足すかどうかは、使う側の usecases の都合で決める（例：T7 で `ShortenUrl` が URL からコードを引く必要が出たので、`UrlRepository` に `find_code` を足した）

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| Protocol を `adapters.py` に置く | `usecases.py` が型を書くために `adapters.py` を import することになり、依存が内側から外側へ向く |
| `abc.ABC` で抽象基底クラスにし、具象クラスに継承させる | 具象クラスが `usecases.py` を import しなければならない。テスト用の `FixedCodeGenerator` なども継承を書かないと、型チェッカーが「型が合わない」と指摘する |
| 型を書かない | `ShortenUrl` を読んだだけでは、保存先にどんなメソッドが要るのかわからない。型チェッカーも食い違いを見つけられない |

## 結果

- import の矢印は、`adapters.py` から `usecases.py` へも向かない。adapters は usecases を import しなくても約束を満たせる
- テストでは、`FixedCodeGenerator` や `SequenceCodeGenerator` のようなテスト用のクラスを、継承なしで `ShortenUrl` に渡せる
- 具象クラスのメソッドが約束とずれても、Python は実行するまで気づかない。ずれを早く見つけるには、型チェッカー（Pylance など）が要る
