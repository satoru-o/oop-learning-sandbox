---
id: "0017"
title: JSON ファイルは、権限 600 で作った .tmp に書いてから付け替える
status: accepted
date: 2026-12-07
layer: adapters
decision: JsonFileUrlRepository._write は .tmp を os.open(..., 0o600) で作り、os.fchmod(fd, 0o600) で付け直してから中身を書き、os.replace で付け替える。本物のファイルは .tmp の権限 600 になる。もうある urls.json が 644 でも、次の書き込みで 600 になる
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - notes/json-file-holes.md
  - "0013"
  - "0015"
supersedes:
superseded_by:
---

# 0017 JSON ファイルは、権限 `600` で作った `.tmp` に書いてから付け替える

## 背景

`_write` は `open(tmp_path, "w")` で `.tmp` を作っていた。
`open` で作るファイルの権限は umask で決まり、umask `0022` では `644` になる。
同じマシンのほかの利用者が `urls.json` を読め、ディレクトリの権限しだいでは書き換えもできた（`notes/json-file-holes.md` の3節）。

## 決定

- `.tmp` を `os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)` で開き、中身を書く前に権限を `600` にする
- 開いたあと `os.fchmod(fd, 0o600)` でも付け直す。`os.open` の `0o600` は新しく作るときだけ効き、前の失敗で残った `.tmp` は元の権限のまま開くため
- `open(fd, "w", encoding="utf-8")` で、開いたファイル記述子に `json.dump` する
- `os.replace` で付け替えると、本物のファイルは `.tmp` の権限 `600` になる

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| 書き終えてから `os.chmod(path, 0o600)` | 書いてから `chmod` するまでのあいだ、ほかの利用者が読める |
| `os.umask(0o077)` を設定してから `open` する | umask はプロセス全体の設定で、ほかのスレッドが作るファイルにも効く。T11 の HTTP の入口はスレッドで動く |
| もうあるファイルの権限を `.tmp` に写す | 前のファイルが `644` なら、`644` のまま続く。このファイルはこのプログラムが毎回書き直すので、権限もこのプログラムが決める。ディレクトリ（0015）は利用者が作ったものかもしれないので触らない |
| `os.fchmod` を書かない | 前の失敗で `644` の `.tmp` が残っていると、本物のファイルも `644` になる。テストで確かめた |

## 結果

- `shorten` のあと、`urls.json` の権限は `600` になった
- 前から使っている `644` の `urls.json` も、次に新しい URL を書き留めたときに `600` になる
- 持ち主本人と root は、これまでどおり読み書きできる。持ち主による書き換えは T16 で見つける
- 残った `.tmp` のテストは、最初 `os.fchmod` を外しても通った。ファイルがないと `__init__` の `_write` が残った `.tmp` を先に使うため。先に `urls.json` を置く形に直した
