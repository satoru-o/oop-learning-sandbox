---
title: CLI の入力と出力（引数・標準出力・標準エラー出力・終了コード）
date: 2026-12-02
topic: python
summary: "シェルで打った単語は sys.argv に入り、main が先頭を除いて Cli.run に渡す。結果は標準出力へ、エラーは print(..., file=sys.stderr) で標準エラー出力へ出し、終了コードで成否を返す。例外は try / except で受け止めて終了コードに変える。テストでは pytest の capsys で2つの出力を分けて受け取る"
related:
  - src/shortener/cli.py
  - tests/test_cli_ca.py
  - adr/0008-cli-receives-usecases-and-returns-exit-code.md
  - adr/0009-cli-output-streams-exit-codes-and-argparse.md
  - notes/argparse-subcommands.md
---

# CLI の入力と出力（引数・標準出力・標準エラー出力・終了コード）

CLI のプログラムは、シェルから単語の並びを受け取り、文字を画面に出し、終了コードを返して終わる。
T9a で `Cli` を作るときに、この3つの扱いでつまずいたので、まとめておく。

## 1. シェルで打った単語は `sys.argv` に入る

シェルで次のように打ったとする。

```
python -m shortener.main shorten https://example.com/very/long/path
```

Python は、打たれた単語を `sys.argv` というリストに入れる。

```python
sys.argv == [".../main.py", "shorten", "https://example.com/very/long/path"]
```

先頭はプログラムのファイル名で、`Cli` には要らない。
そこで main は `sys.argv[1:]`（先頭を除いた残り）を `Cli.run` に渡す。

```python
argv == ["shorten", "https://example.com/very/long/path"]
```

テストはシェルを通らないので、このリストを直接 `cli.run([...])` に渡す。
`Cli.run` から見ると、シェルから来たリストとテストから来たリストは区別がつかない。

`Cli.run` の中で `sys.argv` を読んではいけない。
テストを流しているとき、動いているプログラムは pytest なので、`sys.argv` には pytest を起動したときの単語が入っている（`notes/argparse-subcommands.md` の 5節）。

## 2. 標準出力と標準エラー出力

プログラムが文字を出す先は2つある。

| 出力先 | Python での書き方 | 出すもの |
| --- | --- | --- |
| 標準出力 | `print(x)` | 結果（`Cli` ではコードや URL） |
| 標準エラー出力 | `print(x, file=sys.stderr)` | エラーメッセージ |

`file=sys.stderr` を使うには `import sys` が要る。

どちらも、ふだんはターミナルに同じように表示されるので、見た目では区別がつかない。
違いが出るのは、出力をほかへ流したときである。

```bash
code=$(python -m shortener.main shorten ftp://example.com)
```

`$( )` が受け取るのは標準出力だけである。
エラーメッセージを標準出力に出すと、変数 `code` にエラーメッセージが入ってしまう。
標準エラー出力に出しておけば、`code` は空のままで、メッセージは画面に表示される。

## 3. 終了コード

プログラムは、終わるときに整数を1つ返す。これを終了コードと呼ぶ。
シェルでは、直前のプログラムの終了コードを `echo $?` で見られる。

| 終了コード | 意味 | `Cli` で返す場面 |
| --- | --- | --- |
| 0 | うまくいった | コードや URL を出せた |
| 1 | 失敗した | `InvalidUrlError`、`CodeNotFoundError` |
| 2 | 使い方が間違っている | `argparse` が引数の間違いを見つけた |

シェルスクリプトは、終了コードを見て次の処理に進むかを決める（`&&` は、前のプログラムの終了コードが 0 のときだけ後ろを実行する）。

Python で終了コードを返すには `sys.exit(終了コード)` を呼ぶ。
`Cli.run` は `sys.exit` を呼ばずに終了コードを `return` し、main が `sys.exit(cli.run(sys.argv[1:]))` と書く。
`run` の中で `sys.exit` を呼ぶと、テストの途中でプログラムが止まり、戻り値を確かめられないためである。

## 4. 例外を受け止めて終了コードに変える

`ShortenUrl.execute` は、不正な URL を渡されると `InvalidUrlError` を投げる。
`Cli.run` は、それを `try` / `except` で受け止め、メッセージと終了コードに変える。

10より大きい数をエラーにする例で、書き方を示す。

```python
import sys


class TooBigError(Exception):
    """大きすぎる数のエラー"""


def check(n: int) -> int:
    if n > 10:
        raise TooBigError(n)
    return n


def main(n: int) -> int:
    try:
        result = check(n)
    except TooBigError as e:
        print(f"大きすぎます: {e}", file=sys.stderr)
        return 1
    print(result)
    return 0


print("戻り値:", main(3))
print("戻り値:", main(99))
```

実行結果：

```
大きすぎます: 99
3
戻り値: 0
戻り値: 1
```

「大きすぎます」が先頭に出ているのは、標準エラー出力のほうが先に画面へ書き出されるためである。実行した順番は `main(3)` が先である。

- `try:` の下に、例外を投げるかもしれない呼び出しを書く
- `check(3)` は例外を投げない。`except` の中は飛ばされ、`print(result)` に進んで `0` を返す
- `check(99)` は `raise TooBigError(99)` で例外を投げる。`result` への代入は行われず、すぐに `except TooBigError as e:` の中に進む
- `as e` と書くと、投げられた例外が変数 `e` に入る。`raise TooBigError(99)` のカッコに渡した `99` は、`f"{e}"` で文字列として取り出せる
- `except` の中で `return 1` するので、その下の `print(result)` には進まない

domain の `Url` は `raise InvalidUrlError(self.value)` と書いているので、`except InvalidUrlError as e:` の `e` を文字列にすると、渡された URL になる。
`ResolveUrl` の `raise CodeNotFoundError(code)` も同じで、`e` を文字列にすると、渡されたコードになる。

`try` の中には、例外を投げる行だけを入れる。
`print` と `return 0` を `try` の中に入れても動くが、どの行が例外を投げるのかが読んでわからなくなる。

## 5. テストでは `capsys` で出力を受け取る

テスト関数の引数に `capsys` と書くと、pytest がその関数に `capsys` を渡す。
テストのあいだ、`print` の出力は画面に出る代わりに `capsys` へたまる。

```python
def test_xxx(capsys):
    exit_code = cli.run(["shorten", "ftp://example.com"])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "ftp://example.com" in captured.err
    assert captured.out == ""
```

- `capsys.readouterr()` は、そこまでにたまった出力を返す。`.out` が標準出力、`.err` が標準エラー出力である
- 取り出すと、たまっていた出力は空になる。`run` を2回呼ぶテストでは、2回目の `readouterr()` に2回目の出力だけが入る

T9a の Green では、`except` の中の `print` に `file=sys.stderr` を付け忘れた。
pytest は次のように表示した。

```
E        +  where '' = CaptureResult(out='ftp://example.com\n', err='').err
```

`out` に `'ftp://example.com\n'` が入り、`err` が空である。
メッセージの中身は合っていて、出す先だけが違っていたことが、この1行から読み取れる。

## 6. テストで `subprocess` を使わなかった理由

`subprocess` で本物のプログラムを起動しても、CLI をテストできる。
ただ、T9a の時点の保存先 `InMemoryUrlRepository` は、プログラムを終えると中身が消える。
`shorten` と `resolve` を別々に起動すると、`resolve` からは `shorten` で書き留めた URL が見えない。

そこでテストでは、`make_cli()` が1つの `InMemoryUrlRepository` を `ShortenUrl` と `ResolveUrl` の両方に渡し、1つの `Cli` で `run` を2回呼ぶ。
同じプログラムの中で2回呼ぶので、2回目からも1回目に書き留めた URL が見える。
