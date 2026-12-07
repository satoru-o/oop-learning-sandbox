---
id: "0021"
title: save の読む → 足す → 書くは、<パス>.lock に fcntl.flock でロックを取って行う
status: accepted
date: 2026-12-07
layer: adapters
decision: JsonFileUrlRepository._lock() は <パス>.lock を権限 600 で開いて fcntl.flock(LOCK_EX) を取り、抜けるときに閉じて外す。save の _load → 1件足す → _write と、__init__ の「なければ {} を書く」をロックの中で行う。find と find_code はロックを取らない。.lock は消さない。fcntl のない Windows は考えない
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - notes/file-lock.md
  - notes/json-file-holes.md
  - "0013"
  - "0017"
supersedes:
superseded_by:
---

# 0021 `save` の読む → 足す → 書くは、`<パス>.lock` に `fcntl.flock` でロックを取って行う

## 背景

T10 の打ち合わせで、2つの `shorten` が同時に動くと片方の1件が消える（lost update）と予想し、T14 に積んだ。
T14 で8つのプロセスに20件ずつ同時に `save` させると、次のことが起きた（`notes/file-lock.md`）。

- 160件のうち29件しか残らなかった
- 同じ `urls.json.tmp` を別のプロセスが先に付け替え、`FileNotFoundError` が47回出た
- 同じ `urls.json.tmp` に2つが同時に書き、`urls.json` が `JSONDecodeError: Extra data` で壊れた

T11 の HTTP の入口はリクエストごとにスレッドで動くので、1つのプログラムの中でも同じことが起きる。

## 決定

- `JsonFileUrlRepository._lock()` を `contextlib.contextmanager` で作る。`<パス>.lock` を `os.open(..., os.O_WRONLY | os.O_CREAT, 0o600)` で開き、`fcntl.flock(fd, fcntl.LOCK_EX)` でロックを取る。`with` を抜けると `os.close(fd)` で閉じ、ロックが外れる
- `save` の `_load` → 1件足す → `_write` を、ロックの中で行う
- `__init__` の「ファイルがなければ `{}` を書く」も、ロックの中で「ないか」を確かめてから行う
- `find` と `find_code` はロックを取らない
- `.lock` は権限 `600` で作り、消さない

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| ロックを `urls.json` そのものに取る | `os.replace` のたびに別のファイルに入れ替わるので、古いファイルと新しいファイルに別々のロックが取れてしまう |
| `.tmp` の名前を、プロセスごとに違う名前にする（`tempfile.mkstemp`） | ファイルが壊れることと `FileNotFoundError` は防げるが、lost update は防げない |
| `threading.Lock` を使う | 同じプログラムの中のスレッドしか待たせられない。別々に起動した `shorten` どうしは防げない |
| SQLite に替える | トランザクションを SQLite に任せられるが、保存先をもう1つ作るチケットになる。0003 のとおり usecases は変わらないので、必要になったら替えられる |
| 使い終わったら `.lock` を消す | 消したあとに別のプロセスが作り直した `.lock` と、前の `.lock` で、ロックが2つに分かれる |
| `find` と `find_code` でもロックを取る | `os.replace` で入れ替わるので、読む側には前の中身か新しい中身のどちらかが見える。ロックを待つぶん遅くなるだけ |

## 結果

- 8つのプロセスに合わせて160件、8つのスレッドに合わせて160件を書かせるテストが、Green のあと5回続けて通った。Green の前は2回とも落ちた
- `urls.json` の隣に、空の `urls.json.lock`（権限 `600`）が残る
- `ShortenUrl.execute` の `find_code` → `generate` → `find` → `save` のうち、ロックの中にあるのは `save` だけ。同じ URL を同時に短縮しても、同じコードで同じ URL を2回書くだけなので困らない。違う URL が同時に同じコードにぶつかる場合は、0020 の確かめをすり抜ける
- `fcntl` は Linux と macOS にしかない。このリポジトリは Dev Container（Linux）で動かすので、Windows は考えない
