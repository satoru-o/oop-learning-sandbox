---
title: main をシェルから起動する（python -m・__name__・環境変数・sys.exit）
date: 2026-12-03
topic: python
summary: "python -m shortener.main は PYTHONPATH の下から shortener/main.py を探して起動する。直接起動したファイルの __name__ は \"__main__\" になり、import されたときはモジュール名になるので、if __name__ == \"__main__\": の中だけが起動時に動く。環境変数は os.getenv で読み、なければ None、空なら '' が返る。値はいつも文字列。シェルの VAR=値 コマンド はそのコマンドだけに渡る。run の戻り値は sys.exit に渡さないとシェルには 0 が届く。f-string の {変数} には変数の値が入る"
related:
  - src/shortener/main.py
  - README.md
  - adr/0010-main-reads-salt-from-env-and-stops-without-it.md
  - notes/cli-input-and-output.md
---

# main をシェルから起動する（`python -m`・`__name__`・環境変数・`sys.exit`）

T9b で `main.py` を作り、シェルから起動した。
部品を組み立てる部分（`create_cli()`）は、テストの `make_cli()` と同じ形で書けた。
つまずいたのは、起動のしかた、環境変数、終了コードの渡し方だったので、まとめておく。

## 1. `python -m` でモジュールを起動する

```bash
SHORTENER_SALT=dev-salt PYTHONPATH=10_url_shortener_clean_architecture/src uv run python -m shortener.main shorten https://example.com
```

`-m` は「モジュールの名前を渡すので、そのファイルを探して動かして」という指示である。

- `PYTHONPATH=10_url_shortener_clean_architecture/src` で、「この下からモジュールを探して」と Python に伝える
- `shortener.main` は `src/shortener/main.py` のことになる（`.` がフォルダの区切り）

テストで `from shortener.cli import Cli` と書けるのも同じ仕組みである。
pytest では、`pyproject.toml` の `pythonpath` が `PYTHONPATH` と同じ役をしている。

`-m shortener.main` の後ろに打った単語は `sys.argv` に入る（`notes/cli-input-and-output.md` の1節）。

## 2. `__name__` と `if __name__ == "__main__":`

`__name__` は、Python がファイルごとに自動で入れておく変数である。
次の見本 `src/greet/hello.py` で確かめた。

```python
import sys


def main() -> None:
    print("__name__ は", __name__)
    print("sys.argv は", sys.argv)


if __name__ == "__main__":
    main()
```

直接起動すると、`__name__` に `"__main__"` が入る。

```bash
PYTHONPATH=src python3 -m greet.hello shorten https://example.com
```

実行結果：

```
__name__ は __main__
sys.argv は ['/.../src/greet/hello.py', 'shorten', 'https://example.com']
```

別のファイルから import すると、`__name__` にはモジュールの名前（`"greet.hello"`）が入る。
`if` の中は動かないので、何も表示されない。

```bash
PYTHONPATH=src python3 -c "import greet.hello"
# 何も出ない
```

`if __name__ == "__main__":` は、「直接起動されたときだけ動かす」という意味である。
`main.py` では、この中で `create_cli()` を呼び、`run` に `sys.argv[1:]` を渡している。

## 3. 環境変数

環境変数は、シェルからプログラムに渡す「名前 = 値」の組である。
ソースに書きたくない値（ソルトや API キーなど）や、動かす場所ごとに変えたい値を、外から渡すのに使う。

### シェルで渡す

```bash
# このコマンド1回だけに渡す
GREETING=hello python3 env_demo.py

# このシェルから起動するコマンド全部に渡す
export GREETING=hello
python3 env_demo.py
```

`GREETING=hello コマンド` と1行で書くと、そのコマンドにだけ渡り、次に打ったコマンドには渡らない。
`export` すると、そのシェルを閉じるまで、起動するコマンド全部に渡る。

10章の起動では、`SHORTENER_SALT` と `PYTHONPATH` の2つを、1行で渡している。
`PYTHONPATH` も環境変数で、Python がモジュールを探す場所を伝える（1節）。
シェルがコマンド（`python3` や `uv`）を探す場所を伝える `PATH` も、同じく環境変数である。

### Python で読む

```python
import os

print(repr(os.getenv("GREETING")))
print(repr(os.getenv("GREETING", "default")))
print(repr(os.environ.get("GREETING")))
print(repr(os.environ["GREETING"]))
```

付けたとき・付けないとき・空にしたときで、結果が変わる。

| 書き方 | 付けない | `GREETING=hello` | `GREETING=`（空） |
| --- | --- | --- | --- |
| `os.getenv("GREETING")` | `None` | `'hello'` | `''` |
| `os.getenv("GREETING", "default")` | `'default'` | `'hello'` | `''` |
| `os.environ.get("GREETING")` | `None` | `'hello'` | `''` |
| `os.environ["GREETING"]` | `KeyError` | `'hello'` | `''` |

- `os.getenv` と `os.environ.get` は同じ動きをする。どちらも、なければ `None`（2つ目の引数を渡せばその値）を返す
- `os.environ["名前"]` は `dict` と同じく、なければ `KeyError` を投げる
- 空にしたときは `''` が返る。`os.getenv` の2つ目の引数（`"default"`）は使われない
- `None` と `''` の両方を「ない」として扱うなら、`if not 値:` と書く。`main.py` はこの書き方で、空のソルトも止めている（ADR 0010）

### 値はいつも文字列

```bash
NUM=3 python3 -c 'import os; v = os.getenv("NUM"); print(repr(v), type(v).__name__)'
# '3' str
```

数として使いたいときは、`int(...)` で変える。
Python から書き込むときも文字列しか入らず、`os.environ["N"] = 3` は `TypeError: str expected, not int` になる。

### Python から書き込む

```python
os.environ["MODE"] = "production"   # 書き込む
os.environ.pop("MODE", None)        # 消す（なくてもエラーにしない）
```

書き込んだ値は、そのプログラムと、そこから起動したプログラム（子のプログラム）にだけ渡る。
起動したシェルには戻らない。

```python
import os
import subprocess

os.environ["MODE"] = "production"
subprocess.run(["sh", "-c", "echo 子のプログラムから見た MODE: $MODE"])
```

```bash
python3 child_demo.py; echo "シェルから見た MODE: [$MODE]"
```

実行結果：

```
子のプログラムから見た MODE: production
シェルから見た MODE: []
```

### `.env` ファイル

`python-dotenv` というライブラリの `load_dotenv()` を使うと、`.env` ファイルに書いた `名前=値` を環境変数として読み込める。
`.env` にはソルトのような秘密の値を書くので、`.gitignore` に入れて Git に載せないのが普通である。
10章では使っていない（シェルで毎回渡している）。

## 4. `run` の戻り値は `sys.exit` に渡す

```python
cli.run(sys.argv[1:])            # 戻り値を捨てている
sys.exit(cli.run(sys.argv[1:]))  # 戻り値をシェルに渡す
```

`run` は終了コード（0 か 1）を返すが、返すだけではシェルに届かない。
最後まで動いて終わったプログラムの終了コードは 0 になる。

```bash
python3 -c 'def run(): return 1
run()'; echo "exit=$?"
# exit=0

python3 -c 'import sys
def run(): return 1
sys.exit(run())'; echo "exit=$?"
# exit=1
```

T9b では、最初に `sys.exit` を書き忘れ、不正な URL でもメッセージだけが出て `exit=0` になった。
そのあと `try` / `except` を足したときに `run` を呼ぶ行ごと消してしまい、何も出ずに `exit=0` になった。

例外が受け止められずに落ちたときは、Python が終了コード 1 を返す。
最初に `os.getenv("API_KEY")`（名前の書き間違い）で `AttributeError` になったときの `exit=1` はこれで、`run` が返した 1 ではない。

## 5. f-string の `{変数}` には値が入る

```python
SALT = None
print(f"環境変数 {SALT} が存在しません")
# 環境変数 None が存在しません
```

`{}` の中に書いた変数は、名前ではなく値に置き換わる。
環境変数の名前をメッセージに出したいときは、`{}` を使わずに `"環境変数 SHORTENER_SALT が存在しません"` と文字で書く。
