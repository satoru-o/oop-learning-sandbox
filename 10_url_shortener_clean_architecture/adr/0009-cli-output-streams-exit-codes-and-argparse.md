---
id: "0009"
title: 結果は標準出力・エラーは標準エラー出力に出して終了コード 1 を返し、引数は argparse のサブコマンドで読む
status: accepted
date: 2026-12-02
layer: adapters
decision: Cli.run は、結果を標準出力に出して 0 を返す。InvalidUrlError と CodeNotFoundError は Cli.run が受け止め、説明を付けたメッセージを標準エラー出力に出して 1 を返す。引数は argparse の add_subparsers で shorten <url> / resolve <code> として読み、引数の間違いは argparse が終了コード 2 で止める
related:
  - src/shortener/cli.py
  - tests/test_cli_ca.py
  - notes/cli-input-and-output.md
  - notes/argparse-subcommands.md
  - notes/special-characters-in-url-and-shell.md
  - "0004"
  - "0005"
  - "0007"
  - "0008"
supersedes:
superseded_by:
---

# 0009 結果は標準出力・エラーは標準エラー出力に出して終了コード 1 を返し、引数は `argparse` のサブコマンドで読む

## 背景

`ShortenUrl` は不正な URL に `InvalidUrlError` を、`ResolveUrl` は保存先にないコードに `CodeNotFoundError` を投げる（0004、0005）。
どちらも、CLI が受け止めてメッセージと終了コードに変えると決めていた。
T9a で `Cli` を作るにあたり、次のことを決める必要があった。

- 結果とエラーメッセージを、標準出力と標準エラー出力のどちらに出すか
- 終了コードをいくつにするか
- コマンドライン引数をどう読むか

## 決定

- うまくいったら、結果（コードまたは URL）を標準出力に出して 0 を返す
- `InvalidUrlError` と `CodeNotFoundError` は `Cli.run` が `try` / `except` で受け止める。メッセージを標準エラー出力に出して 1 を返す
- メッセージには説明を付ける（`不正な URL です: ftp://example.com`、`コードが見つかりません: nothing`）。例外が持っている URL やコードを、説明のあとに入れる
- `try` の中には `execute` の行だけを入れる。`print` と `return 0` は `try` / `except` のあとに書く
- コマンドライン引数は `argparse` の `add_subparsers` で読む。コマンドは `shorten <url>` と `resolve <code>`
- 引数の間違い（コマンドがない、値がない、知らないコマンド）は、`argparse` が使い方のメッセージを標準エラー出力に出し、`sys.exit(2)` で止める

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| エラーメッセージも標準出力に出す | シェルで `code=$(... shorten ...)` と結果を変数に受けると、エラーメッセージが変数に入る |
| `Cli` は例外を受け止めず、main が受け止める | main の仕事は組み立てだけにしたい。例外を表示と終了コードに変えるのは、外の世界の形式に合わせる仕事なので `Cli`（adapters）が受け持つ。main で受け止めると、テストで確かめられない |
| メッセージに URL やコードだけを出す | Green ではこの形だった。`ftp://example.com` とだけ出ても、利用者には何がいけなかったのかわからない |
| `argv[0]` と `argv[1]` を自分で読む | Green ではこの形で4件とも通った。ただ、知らないコマンドを渡すと `run` が `None` を返し、値を付け忘れると `IndexError` が出た。`if` で防ぐこともできるが、`argparse` は使い方のメッセージと `--help` も作る |
| 引数の間違いも `run` の中で受け止めて終了コードを返す | `run` の中で `SystemExit` を受け止めれば書けるが、引数の間違いのテストを書いていないので、今はやらない |

## 結果

- テストは、`capsys.readouterr()` の `.out` と `.err` を分けて確かめる。エラーのときは `.out` が空であることも確かめる
- `argparse` のエラーメッセージは英語で出る。`InvalidUrlError` と `CodeNotFoundError` のメッセージは日本語なので、言語がそろっていない
- `argparse` は `-` で始まる単語をオプションとして読む。`HashCodeGenerator` のコードはおよそ64個に1個が `-` で始まり、`resolve -ZvehWG` は `SystemExit: 2` になる（0007、notes/argparse-subcommands.md）。手当ては T9c で決める
- 「`run` は `sys.exit` を呼ばない」（0008）の例外は、`argparse` が引数の間違いで止めるときだけになる
