---
id: "0008"
title: Cli は __init__ でユースケースを受け取り、run(argv) で終了コードを返す
status: accepted
date: 2026-12-02
layer: adapters
decision: CLI は cli.py の Cli クラスにし、__init__ のキーワード引数 shorten_url / resolve_url で ShortenUrl と ResolveUrl を受け取る。保存先とコード生成器は受け取らない。run(argv) は引数のリストを受け取って終了コードを返し、sys.argv も sys.exit も使わない。テストは capsys で出力を受け取る
related:
  - src/shortener/cli.py
  - tests/test_cli_ca.py
  - notes/cli-input-and-output.md
  - notes/clean-architecture-layers.md
  - "0003"
  - "0009"
supersedes:
superseded_by:
---

# 0008 `Cli` は `__init__` でユースケースを受け取り、`run(argv)` で終了コードを返す

## 背景

T8 までで、`ShortenUrl` と `ResolveUrl`、保存先 `InMemoryUrlRepository`、コード生成器 `HashCodeGenerator` ができた。
利用者がシェルから使えるように、CLI を作る必要があった（T9a）。
次のことを決める必要があった。

- CLI に何を渡すか（ユースケースか、保存先とコード生成器か）
- CLI をどのファイルに置くか
- テストから CLI をどう呼び、出力をどう確かめるか

あわせて、`InMemoryUrlRepository` はプログラムを終えると中身が消えることがわかった。
シェルで `shorten` と `resolve` を別々に打つと、`resolve` からは `shorten` で書き留めた URL が見えない。

## 決定

- 保存先は `InMemoryUrlRepository` のまま T9a を進める。シェルで `shorten` から `resolve` まで通るのは、T10 で JSON ファイル版に替えてから
- CLI は `src/shortener/cli.py` の `Cli` クラスにする。層は adapters
- `Cli` は `__init__` のキーワード引数 `shorten_url` と `resolve_url` で、`ShortenUrl` と `ResolveUrl` を受け取る。保存先とコード生成器は受け取らない
- `Cli` は `run(argv: list[str]) -> int` で呼ぶ。`argv` は、シェルで打った単語からプログラム名を除いたリスト。戻り値は終了コード
- `run` の中では `sys.argv` を読まず、`sys.exit` も呼ばない。main が `sys.exit(cli.run(sys.argv[1:]))` と書く
- コマンドライン引数を読むパーサーも `Cli` に置く。パーサーを作る処理は `_build_parser` に分け、`__init__` で1回だけ作る
- テストは `Cli` を Python から直接呼び、出力を pytest の `capsys` で受け取る。テストの `make_cli()` が main の代わりに組み立てる。1つの `InMemoryUrlRepository` を `ShortenUrl` と `ResolveUrl` の両方に渡す

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `Cli` が保存先とコード生成器を受け取り、中で `ShortenUrl` を作る | 組み立てる場所が main と `Cli` の2か所に分かれる。`Cli` の仕事（引数を読む・ユースケースを呼ぶ・表示する）には `execute` があれば足りる |
| `Cli` を `adapters.py` に置く | `adapters.py` の部品はユースケースから呼ばれる側で、`Cli` はユースケースを呼ぶ側である。呼ぶ向きが逆なので、ファイルを分けて読み分けやすくした。層は import の向きで決まるので、ファイルを分けても adapters のまま |
| `run` の中で `sys.argv` を読み、`sys.exit` を呼ぶ | テストから引数を渡せない。テストの途中でプログラムが止まり、戻り値を確かめられない |
| パーサーを別のクラス（例：`CliParser`）に分ける | コマンドを足すときは、パーサーへの登録と `run` の分岐をいっしょに直す。同じ理由で2つのクラスを毎回直すことになり、分けた意味がない。`run` を読みやすくするには、`Cli` の中でメソッドを分ければ足りる |
| パーサーを `run` の中にじかに書く | `run` に「コマンドの形の定義」と「受け取った引数の処理」が混ざり、読みにくい |
| `subprocess` で本物のプログラムを起動してテストする | `shorten` と `resolve` が別のプログラムになり、`InMemoryUrlRepository` の中身が消える。`shorten` したコードを `resolve` するテストが必ず落ちる |
| T10（JSON ファイル版の保存先）を先にやる | シェルで通せるようになるが、T9a と T10 の2つの変更が混ざる。テストでは同じ保存先を渡せば確かめられるので、順番は変えなかった |

## 結果

- 具象クラス（`InMemoryUrlRepository`、`HashCodeGenerator`）を作るのは、main（T9b）とテストの `make_cli()` だけになる
- `Cli` は usecases と domain だけを import する。`Cli` を import するのは main だけ
- `run` はシェルから来たリストとテストから来たリストを区別しないので、テストでシェルを使わずに確かめられる
- `argparse` は引数の間違いに自分で `sys.exit(2)` を呼ぶので、「`run` は `sys.exit` を呼ばない」の例外になる（0009）
- 4件のテスト（shorten 成功・不正な URL・shorten してから resolve・保存先にないコード）で `Cli` を確かめる。main は T9b で、シェルで動かして確かめる
