---
id: "0010"
title: main はソルトを環境変数 SHORTENER_SALT から読み、設定されていないか空なら止まる
status: accepted
date: 2026-12-03
layer: main
decision: main.py は os.getenv("SHORTENER_SALT") でソルトを読む。None でも空の文字列でも（if not SHORTENER_SALT:）create_cli() が ValueError を投げ、if __name__ == "__main__": の中で受け止めてメッセージを標準エラー出力に出し、sys.exit(1) で止まる。組み立ては create_cli() に書き、sys.exit(cli.run(sys.argv[1:])) で終了コードをシェルに渡す
related:
  - src/shortener/main.py
  - README.md
  - notes/main-module-and-environment-variables.md
  - "0007"
  - "0008"
  - "0009"
supersedes:
superseded_by:
---

# 0010 main はソルトを環境変数 `SHORTENER_SALT` から読み、設定されていないか空なら止まる

## 背景

T9a で `Cli` ができ、シェルから起動するには、部品を作って組み立てる main が要った（T9b）。
`HashCodeGenerator` はソルトを `salt` で受け取る（0007）。
ソルトを main が環境変数 `SHORTENER_SALT` から読むことは、T9 の打ち合わせで決めていた。
`main.py` に定数で書くと、ソースを読んだ人にソルトがわかってしまうためである。

作りながら、次のことを決める必要があった。

- ソルトがないときに、どこで確かめて、どう止めるか
- 空の文字列（`SHORTENER_SALT=`）を「ない」として扱うか

`os.getenv` は、環境変数が設定されていなければ `None` を返す。
`None` のまま `HashCodeGenerator` に渡すと、中の `salt.encode()` で `AttributeError` になり、トレースバックを出して落ちる。

## 決定

- 組み立ては `create_cli()` に書く。テストの `make_cli()` と同じく、保存先を1つ作って `ShortenUrl` と `ResolveUrl` の両方に渡す
- ソルトは `os.getenv("SHORTENER_SALT")` で読む
- `None` でも空の文字列でも、`create_cli()` が `ValueError("環境変数 SHORTENER_SALT が存在しません")` を投げる（`if not SHORTENER_SALT:`）
- `if __name__ == "__main__":` の中で `create_cli()` を `try` / `except ValueError` で囲み、メッセージを標準エラー出力に出して `sys.exit(1)` で止める
- 作れたら `sys.exit(cli.run(sys.argv[1:]))` で、`run` が返した終了コードをシェルに渡す

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `if SHORTENER_SALT is None:` で、設定されていないときだけ止める | 空の文字列が通り、空の鍵でコードが作られる。空の鍵なら、ソースを読まなくても誰でも同じコードを作れるので、ソルトを環境変数に出した意味がなくなる |
| `create_cli()` で確かめず、`if __name__ == "__main__":` の中で直接確かめて止める | これでも動く。`create_cli()` に確かめる処理を入れたので、`create_cli()` を呼ぶだけで「ソルトがあるときだけ組み立てる」が守られる。止め方（標準エラー出力と終了コード 1）は、`Cli.run` が `InvalidUrlError` を受け止める形（0009）とそろえた |
| `ValueError` を受け止めず、トレースバックのまま落とす | Python が落ちたときにも終了コードは 1 になるが、利用者には何をすればよいかが読み取りにくい。0009 で「エラーはメッセージを標準エラー出力に出して 1 を返す」と決めたのとそろわない |
| ソルトがなければ、決まったソルトを使って動かす（`os.getenv("SHORTENER_SALT", "default")`） | 決まったソルトはソースに書くことになり、定数で書くのと同じになる |

## 結果

- シェルで `SHORTENER_SALT` を付けずに起動すると、`環境変数 SHORTENER_SALT が存在しません` が標準エラー出力に出て、終了コード 1 で止まる。空の文字列でも同じ
- `SHORTENER_SALT=dev-salt` で `shorten https://example.com/very/long/path` を打つと `re71xwq` が出る。ソルトを `other` に変えると `R8LOZ2_` になる
- 具象クラスを作るのは main の `create_cli()` とテストの `make_cli()` の2か所だけ（0008）
- main はテストを書かず、シェルで確かめた。起動のしかたは `README.md` の「実行方法」に書いた
- ソルトはモジュールを読み込んだときに1回だけ読む（`main.py` の一番上の `SHORTENER_SALT = os.getenv(...)`）
