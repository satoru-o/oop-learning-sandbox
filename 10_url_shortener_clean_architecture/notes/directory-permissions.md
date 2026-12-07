---
title: ディレクトリの権限（r・w・x）と os.makedirs の mode
date: 2026-12-07
topic: security
summary: "ディレクトリの r は中の名前の一覧、w は中にファイルを作る・消す・名前を変える、x は中のファイルを開く・通り抜ける。600 のディレクトリには x がないので、持ち主でも中に urls.json.tmp を開けない。持ち主だけにするなら 700。os.makedirs の mode が効くのはいちばん奥だけで、途中のディレクトリは umask に従う。os.path.dirname(\"urls.json\") は \"\" で、os.makedirs(\"\") は FileNotFoundError になる"
related:
  - src/shortener/adapters.py
  - adr/0015-json-file-repository-creates-directory-with-700.md
  - notes/json-file-holes.md
---

# ディレクトリの権限（`r`・`w`・`x`）と `os.makedirs` の `mode`

T17 の打ち合わせで、ユーザーは「作るディレクトリの権限は `600`」と答えた。
ファイルを持ち主だけにするときの `600` を、ディレクトリにもそのまま使おうとした。
ディレクトリでは3つの権限の意味が違うので、`600` では持ち主も使えない。

## 1. ディレクトリの `r`・`w`・`x`

| 権限 | ファイルでは | ディレクトリでは |
| --- | --- | --- |
| `r` | 中身を読む | 中のファイルの名前を一覧する（`ls`） |
| `w` | 中身を書く | 中にファイルを作る・消す・名前を変える（`os.replace` もここ） |
| `x` | プログラムとして実行する | 中のファイルを開く・通り抜けて奥へ進む |

`600` は `rw-------` で、`x` がない。
Claude のシェルで試した。

```python
os.makedirs("d600", mode=0o600)
open("d600/urls.json.tmp", "w")
# PermissionError [Errno 13] Permission denied: 'd600/urls.json.tmp'
```

持ち主でも、`x` がないディレクトリの中のファイルは開けない。
持ち主だけが使えるディレクトリにするには `700`（`rwx------`）にする。
同じシェルの `~/.local/share/` も `700` だった。

## 2. `os.makedirs` の `mode` が効くのは、いちばん奥だけ

```python
os.makedirs("x/y/z", mode=0o700)
# x: 755, x/y: 755, x/y/z: 700
```

途中の `x` と `x/y` は、`mode` ではなく umask で決まる。
Claude のシェルの umask は `0022` で、`777` から `022` を引いた `755` になった。

`mode` も umask の影響を受ける。
`0o700` は umask `0022` で引かれる部分がないので、`700` のまま残る。

## 3. `exist_ok=True`

`os.makedirs` は、ディレクトリがもうあると `FileExistsError` を投げる。
`exist_ok=True` を付けると、もうあるときは何もしない。
このとき、もうあるディレクトリの権限は変わらない。
T17 では、これを使って「もうあるディレクトリの権限には触らない」を満たした。

## 4. `os.path.dirname` が `""` を返すとき

```python
os.path.dirname(".../shortener/urls.json")  # '.../shortener'
os.path.dirname("urls.json")                # ''
os.makedirs("", mode=0o700, exist_ok=True)
# FileNotFoundError: [Errno 2] No such file or directory: ''
```

`SHORTENER_DATA_FILE=urls.json` のようにディレクトリを含まないパスでは、作るディレクトリがない。
`JsonFileUrlRepository.__init__` は `if directory:` で、このときに `os.makedirs` を飛ばしている。
