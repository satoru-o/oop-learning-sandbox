---
id: "0014"
title: 環境変数は .env に書いて uv run --env-file で渡し、.env は .gitignore に入れて権限 600 にする
status: accepted
date: 2026-12-07
layer: main
decision: SHORTENER_SALT・SHORTENER_DATA_FILE・PYTHONPATH は 10_url_shortener_clean_architecture/.env に書き、uv run --env-file で渡す。main は今までどおり os.getenv で読むだけで、python-dotenv は使わない。.env は .gitignore に入れ、chmod 600 で持ち主だけが読める権限にする。SHORTENER_DATA_FILE は必須のまま残す
related:
  - README.md
  - ../.gitignore
  - src/shortener/main.py
  - notes/uv-run-env-file.md
  - notes/json-file-holes.md
  - "0010"
  - "0012"
supersedes:
superseded_by:
---

# 0014 環境変数は `.env` に書いて `uv run --env-file` で渡し、`.env` は `.gitignore` に入れて権限 `600` にする

## 背景

T10 までで、CLI を起動するたびに、次の3つの環境変数をコマンドの先頭に並べていた。

```bash
SHORTENER_SALT=dev-salt SHORTENER_DATA_FILE=$HOME/.local/share/shortener/urls.json PYTHONPATH=10_url_shortener_clean_architecture/src uv run python -m shortener.main shorten <URL>
```

T17 の打ち合わせで、ユーザーが「`SHORTENER_DATA_FILE` は残すが、いちいち設定するのが面倒」と言った。
そこで、環境変数をファイルに書いておき、起動のときに読ませることにした（T19）。

決める必要があったのは次のこと。

- ファイルをだれが読んで、環境変数にするか
- ソルトを書いたファイルを、git とほかの利用者からどう守るか

## 決定

- 環境変数は `10_url_shortener_clean_architecture/.env` に `名前=値` で書く
- `uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main ...` で起動する。`uv` が `.env` を読み、環境変数を足してから Python を起動する
- main は今までどおり `os.getenv` で読む。`main.py` は変えない
- `.env` は、リポジトリの一番上の `.gitignore` に入れる
- `.env` は `chmod 600` で、持ち主だけが読み書きできる権限にする。`chmod` は git に入らないので、README に手順として書く
- README に書くソルトは `<自分で決めたソルト>` にする。ソルトは各自が `secrets.token_urlsafe(32)` などで作る
- `SHORTENER_DATA_FILE` は必須のまま残す（0012）

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `python-dotenv` を入れ、main で `load_dotenv()` を呼ぶ | 依存ライブラリが増え、`main.py` も変わる。`uv run --env-file` なら、どちらも変わらない |
| `SHORTENER_DATA_FILE` を設定しなくても動くようにし、main が XDG の決まりで `~/.local/share/shortener/urls.json` を決める | ユーザーは `SHORTENER_DATA_FILE` を残すほうを選んだ。設定の手間は `.env` でなくせる |
| README の例のソルト `dev-salt` をそのまま `.env` に書く | `dev-salt` は git の履歴に残っていて、だれでも読める |
| `.env` を `644` のままにする | 同じマシンのほかの利用者がソルトを読める。ユーザーが作った `.env` は `-rw-r--r--` だった |

## 結果

- 起動のコマンドが `uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main shorten <URL>` だけになった
- `git status` に `.env` は出てこない
- `chmod 600` のあとも、`uv` は持ち主の `vscode` として動くので `.env` を読める。`shorten https://example.com/very/long/path` → `ucpJ5q7`、`resolve ucpJ5q7` → 元の URL で、どちらも終了コード 0 だった
- ソルトが漏れると、`urls.json` を書き換えた人が、書き換えた URL に合うコードを自分で計算できる。T16 で予定している書き換えの検出は、ソルトが秘密であることを前提にしている
- `.env` のある場所から起動する前提なので、`PYTHONPATH` は相対パスのまま書いている。リポジトリの一番上以外から打つと、`shortener` が見つからない
