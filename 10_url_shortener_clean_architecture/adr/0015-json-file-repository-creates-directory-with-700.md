---
id: "0015"
title: JsonFileUrlRepository は、SHORTENER_DATA_FILE のディレクトリがなければ権限 700 で作る
status: accepted
date: 2026-12-07
layer: adapters
decision: JsonFileUrlRepository.__init__ は os.path.dirname(path) を os.makedirs(directory, mode=0o700, exist_ok=True) で作る。もうあるディレクトリの権限には触らない。dirname が "" のときは作らない。書き込み権限のない場所で起きる PermissionError は扱わない。SHORTENER_DATA_FILE は必須のまま
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - README.md
  - notes/directory-permissions.md
  - "0012"
  - "0014"
supersedes:
superseded_by:
---

# 0015 `JsonFileUrlRepository` は、`SHORTENER_DATA_FILE` のディレクトリがなければ権限 `700` で作る

## 背景

T10 の `JsonFileUrlRepository.__init__` は、ファイルがなければ `_write({})` で作る。
ディレクトリがないと、`_write` の `open(tmp_path, "w", ...)` が `FileNotFoundError: ... nodir/urls.json.tmp` を投げ、main からトレースバックが出ていた。

XDG の決まりどおり `SHORTENER_DATA_FILE=${HOME}/.local/share/shortener/urls.json` にすると、`shortener/` は最初は存在しない。
初めて起動した利用者が、必ずここに当たる。

## 決定

- ディレクトリがなければ、`JsonFileUrlRepository.__init__` が作る。あれば、そのまま使う
- `os.makedirs(directory, mode=0o700, exist_ok=True)` で作る。途中のディレクトリもまとめて作る
- 作るディレクトリの権限は `700`（持ち主だけ）
- もうあるディレクトリの権限には触らない
- `"urls.json"` のようにディレクトリを含まないパスでは、`os.path.dirname` が `""` を返すので作らない
- 書き込み権限のない場所（`/root/shortener` など）の下で起きる `PermissionError` は扱わない。`SHORTENER_DATA_FILE` を設定するのは起動する本人で、そういう場所は指定しないため
- `SHORTENER_DATA_FILE` は必須のまま残す。設定の手間は `.env` でなくす（0014）

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| ディレクトリがなければ、メッセージを出して終了コード 1 で止まる | 利用者に `mkdir -p` を打たせることになる。ユーザーが「パスを打たせるのはあれなので、システム側でなければ作る」と決めた |
| main が XDG の決まりでパスを決め、`SHORTENER_DATA_FILE` をなくす | ユーザーは `SHORTENER_DATA_FILE` を残すほうを選んだ |
| ディレクトリの権限を、ファイルと同じ `600` にする | ディレクトリでは `x` がないと中のファイルを開けない。`mode=0o600` で作ったディレクトリに `urls.json.tmp` を開くと、持ち主でも `PermissionError` になった |
| もうあるディレクトリも `700` に `chmod` する | 利用者が自分で決めた権限を、何も言わずに変えることになる |
| main で、`JsonFileUrlRepository` を作る前にディレクトリを確かめる | ファイルがなければ作るのは `JsonFileUrlRepository.__init__` なので、ディレクトリも同じ場所で作るほうが読みやすい。テストも `tests/test_adapters_ca.py` で書ける |

## 結果

- `SHORTENER_DATA_FILE` を、まだない `.../t17/shortener/urls.json` にして `shorten` を打つと、トレースバックなしでコードが出て、終了コード 0 だった
- `mode` が効くのはいちばん奥のディレクトリだけで、途中のディレクトリは umask に従う。Claude のシェル（umask `0022`）では、`t17` が `755`、`shortener` が `700` になった
- README から「先に `mkdir -p` で作っておく」を消した
- Green は、ユーザーに頼まれて Claude が書いた
