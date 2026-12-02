---
title: argparse のサブコマンドでコマンドライン引数を読む
date: 2026-12-02
topic: python
summary: "argparse は標準ライブラリのコマンドライン引数を読む部品で、add_subparsers でコマンド名を、add_argument で受け取る値を登録する。parse_args にリストを渡すと値が属性に入る。引数が足りないときや知らないコマンドのときは、自分でメッセージを出して sys.exit(2) を呼ぶ。parse_args には run の引数 argv を渡し、sys.argv は読まない"
related:
  - src/shortener/cli.py
  - tests/test_cli_ca.py
  - adr/0009-cli-output-streams-exit-codes-and-argparse.md
  - notes/cli-input-and-output.md
  - notes/special-characters-in-url-and-shell.md
---

# argparse のサブコマンドでコマンドライン引数を読む

## 1. argparse とは

`argparse` は、Python の標準ライブラリに入っている、コマンドライン引数を読むための部品である。
`pip install` は要らず、`import argparse` で使える。

「どんなコマンドがあって、それぞれ何を受け取るか」を先に登録しておく。
`argparse` は、渡されたリストを登録内容に沿って読み分け、間違っていればエラーにする。

## 2. 例：`hello <名前>` と `bye <名前>`

```python
import argparse
import sys

parser = argparse.ArgumentParser(prog="greet", description="あいさつするプログラム")
subparsers = parser.add_subparsers(dest="command", required=True)
hello = subparsers.add_parser("hello", help="こんにちはと言う")
hello.add_argument("name", help="相手の名前")
bye = subparsers.add_parser("bye", help="さようならと言う")
bye.add_argument("name", help="相手の名前")

args = parser.parse_args(sys.argv[1:])
if args.command == "hello":
    print(f"こんにちは、{args.name}さん")
elif args.command == "bye":
    print(f"さようなら、{args.name}さん")
```

| 行 | 何をするか |
| --- | --- |
| `ArgumentParser(...)` | 引数を読むオブジェクトを作る。`prog` はエラーや `--help` に出るプログラム名 |
| `add_subparsers(dest="command", required=True)` | 最初の単語をコマンド名として読むと登録する。読んだコマンド名は `args.command` に入る。`required=True` は、コマンド名を省略できないという意味 |
| `add_parser("hello")` | `hello` というコマンドを登録する |
| `hello.add_argument("name")` | `hello` のあとに単語を1つ受け取り、`args.name` に入れる |
| `parse_args(リスト)` | リストを読み、結果を `args` に入れて返す |

`parse_args(["hello", "Taro"])` の結果は次のとおり。

```python
Namespace(command='hello', name='Taro')
```

`help="..."` に書いた説明は、`--help` の一覧に表示される。

## 3. いろいろな打ち方で動かす

この例はファイル1つで main を兼ねているので、`parse_args(sys.argv[1:])` と書いている（`Cli` では書き方が違う。5節）。

| 打ったもの | 出力 | 終了コード |
| --- | --- | --- |
| `hello Taro` | `こんにちは、Taroさん` | 0 |
| （何もなし） | `greet: error: the following arguments are required: command` | 2 |
| `hello`（名前なし） | `greet hello: error: the following arguments are required: name` | 2 |
| `goodnight Taro` | `greet: error: argument command: invalid choice: 'goodnight' (choose from 'hello', 'bye')` | 2 |
| `--help` | 使えるコマンドの一覧と説明 | 0 |

エラーの行は、どれも `argparse` が標準エラー出力に出している。
エラーの前には `usage: greet [-h] {hello,bye} ...` のような使い方の行も出る。
メッセージは英語で、文面は変えにくい。

## 4. 自分で `argv[0]` と `argv[1]` を読む場合との違い

T9a の Green では、`argparse` を使わず、`argv[0]` でコマンドを見分け、`argv[1]` を値として使った。
正しく打たれたときはこれで動く。困るのは、間違って打たれたときである。

| 渡したリスト | 自分で読んだとき | `argparse` で読んだとき |
| --- | --- | --- |
| `["shorten"]`（URL なし） | `argv[1]` で `IndexError` が出て、トレースバックが利用者に見える | 使い方のメッセージを出して終了コード 2 |
| `["hello", "https://..."]`（知らないコマンド） | どちらの `if` にも入らず、何も出さずに `None` を返す | 使い方のメッセージを出して終了コード 2 |

自分で読む形のまま防ぐなら、`len(argv)` の確認や、知らないコマンドのときのメッセージを `if` で書くことになる。
コマンドが2つしかないので、それでも書く量は多くない。メッセージを日本語にできる利点もある。
T9a では、`--help` も手に入る `argparse` を選んだ。

## 5. `parse_args` には `run` の引数 `argv` を渡す

`Cli` では、パーサーを `_build_parser` で作り、`run(argv)` の中で `self._parser.parse_args(argv)` を呼ぶ。

Refactor の途中で、`parse_args(sys.argv[1:])` と書いてしまったことがある。
4件のテストがすべて `SystemExit: 2` で落ち、次のメッセージが出た。

```
shortener: error: argument command: invalid choice: '10_url_shortener_clean_architecture' (choose from 'shorten', 'resolve')
```

テストを流しているとき、動いているプログラムは pytest である。
`sys.argv` には、`uv run pytest 10_url_shortener_clean_architecture -q` と打ったときの単語が入っている。

```python
sys.argv == [".../pytest", "10_url_shortener_clean_architecture", "-q"]
```

`argparse` は `"10_url_shortener_clean_architecture"` をコマンド名として読み、`shorten` でも `resolve` でもないのでエラーにした。
テストが `cli.run(["resolve", "nothing"])` で渡したリストは引数 `argv` に入っていたが、使われなかった。

`sys.argv[1:]` を切り出すのは main の仕事である。`run` は渡された `argv` を使う。

## 6. `argparse` は自分で `sys.exit(2)` を呼ぶ

`argparse` は、引数の間違いを見つけると、メッセージを出してから `sys.exit(2)` を呼ぶ。
`sys.exit` は `SystemExit` という例外を投げてプログラムを止める。
pytest の中で起きると、テストは `SystemExit: 2` で落ちる。

`Cli.run` は「`sys.exit` を呼ばずに終了コードを返す」と決めたが、引数の間違いだけはこの例外になる（ADR 0009）。
T9a では引数の間違いのテストを書いていないので、このままにしている。

## 7. `-` で始まる値はオプションと読まれる

`argparse` は、`-` で始まる単語をオプション（`-h` など）として読む。
`HashCodeGenerator` のコードは、およそ64個に1個が `-` で始まる（`notes/special-characters-in-url-and-shell.md`）。

`HashCodeGenerator(salt="test-salt")` で `https://example.com/12` を短縮すると、コードは `-ZvehWG` になる。
これを `Cli.run` で引いた結果は次のとおり。

| 渡したリスト | 結果 |
| --- | --- |
| `["resolve", "-ZvehWG"]` | `shortener resolve: error: the following arguments are required: code` を出し、`SystemExit: 2` |
| `["resolve", "--", "-ZvehWG"]` | `https://example.com/12` を出し、0 を返す |

1行目では、`argparse` が `-ZvehWG` をオプションとして読み、位置引数 `code` は渡されていないとみなしている。

`--` のあとの単語は、オプションとして読まれない。
手当てのしかたは T9c で決める。
