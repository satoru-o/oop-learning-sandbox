---
title: uv run --env-file で .env の環境変数を渡す
date: 2026-12-07
topic: tooling
summary: "uv run --env-file <ファイル> は、ファイルを1行ずつ読み、名前=値 を環境変数に足してから Python を起動する。main は os.getenv で読むだけなので変わらない。# の行はコメント、\"...\" は引用符が外れる。${HOME} と $HOME は展開されるが ~ は展開されない。同じ名前をコマンドの先頭でも渡すとそちらが勝つ。値が入るのは uv が起動した Python の中だけで、打っているシェルには残らない"
related:
  - README.md
  - adr/0014-env-file-with-uv-run-and-gitignore.md
  - notes/main-module-and-environment-variables.md
---

# `uv run --env-file` で `.env` の環境変数を渡す

T19 で、環境変数を `.env` に書いて渡すことにした。
`uv run --env-file` を提案したところ、ユーザーから「`uv run --env-file` ってなに？」と聞かれたので、まとめておく。

## 1. 何をするオプションか

`--env-file` は、`uv run` に「このファイルに書いた環境変数を足してから、Python を起動して」と指示するオプションである。

T10 までは、環境変数をコマンドの先頭に毎回並べていた（`notes/main-module-and-environment-variables.md` の3節）。

```bash
SHORTENER_SALT=dev-salt SHORTENER_DATA_FILE=... PYTHONPATH=... uv run python -m shortener.main shorten <URL>
```

`--env-file` を使うと、`名前=値` の部分を1つのファイルに書いておける。

```bash
# 10_url_shortener_clean_architecture/.env
SHORTENER_SALT=<自分で決めたソルト>
SHORTENER_DATA_FILE=${HOME}/.local/share/shortener/urls.json
PYTHONPATH=10_url_shortener_clean_architecture/src
```

```bash
uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main shorten <URL>
```

## 2. 中で起きていること

1. `uv` が `.env` を1行ずつ読む
2. `uv` が、読んだ `名前=値` を環境変数に足した状態で、`python -m shortener.main` を起動する
3. main の `os.getenv("SHORTENER_SALT")` が、`.env` に書いた値を受け取る

main からは、コマンドの先頭に並べたときと区別がつかない。
そのため、`main.py` は1行も変えずに済んだ。

## 3. Claude のシェルで確かめた動き

次の `.env` で試した。

```
FOO=from-file
# コメント
BAR="quoted value"
```

| 打ったもの | 結果 |
| --- | --- |
| `uv run --env-file .env python -c '...print(os.getenv("FOO"), os.getenv("BAR"))'` | `from-file \| quoted value`。`#` の行は飛ばされ、`"..."` の引用符は外れる |
| `FOO=from-shell uv run --env-file .env python ...` | `from-shell`。コマンドの先頭で渡した値のほうが使われる |
| `uv run python ...`（`--env-file` なし） | `None` |
| そのあとシェルで `echo $FOO` | 空。値が入るのは `uv` が起動した Python の中だけで、打っているシェルには残らない |

`~` が展開されるかも試した。

```
A=${HOME}/x
B=$HOME/y
C=~/z
```

結果は `/home/vscode/x /home/vscode/y ~/z` だった。
`${HOME}` と `$HOME` は展開されるが、`~` は文字のまま残る。
`~` はシェルが展開する記号で、`uv` は展開しないためである。

コマンドの先頭で渡した値が勝つので、1回だけ保存先を替えたいときは次のように打てる。

```bash
SHORTENER_DATA_FILE=/tmp/urls.json uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main shorten <URL>
```

## 4. `.env` を守る

`.env` にはソルトを書くので、次の2つをした。

- `.gitignore` に `.env` を足した。`git check-ignore -v 10_url_shortener_clean_architecture/.env` を打つと `.gitignore:7:.env` と出て、無視されていることがわかる
- `chmod 600` にした。ユーザーが作った `.env` は `-rw-r--r--`（`644`）で、同じマシンのほかの利用者も読めた。`chmod 600` のあとは `-rw-------` になる

ソルトは、Claude との会話に通さないように、ユーザーが手元で作った。

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

`secrets.token_urlsafe(32)` は、32 バイトの乱数を URL に使える文字で書き表す。
できる文字列は 43 文字になる。
