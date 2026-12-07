---
title: 同時に書くと壊れる JSON ファイルと fcntl.flock
date: 2026-12-07
topic: concurrency
summary: "8つのプロセスが同じ urls.json に20件ずつ save すると、160件のうち29件しか残らず、FileNotFoundError が47回出て、最後は urls.json が JSONDecodeError: Extra data で壊れた。同じ urls.json.tmp に2つが同時に書いたため。fcntl.flock で <パス>.lock にロックを取り、読む → 足す → 書くのあいだ、ほかのプロセスとスレッドを待たせて防いだ。urls.json は os.replace で入れ替わるので、ロックは別ファイルに取る"
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - adr/0021-file-lock-around-save.md
  - notes/json-file-holes.md
---

# 同時に書くと壊れる JSON ファイルと `fcntl.flock`

T10 の打ち合わせで、2つの `shorten` が同時に動くと片方の1件が消える（lost update）と予想し、T14 に積んだ（`notes/json-file-holes.md` の2節）。
T14 で実際に試すと、予想よりひどいことが起きた。

## 1. 試したこと

8つのプロセスが、同じ `urls.json` に、ほかと重ならないコードで20件ずつ `save` した。合わせて160件。

```python
def work(args):
    path, worker = args
    repo = JsonFileUrlRepository(path=path)
    for i in range(20):
        repo.save(f"w{worker}n{i}", f"https://example.com/{worker}/{i}")

with ProcessPoolExecutor(8) as ex:
    ex.map(work, [(path, w) for w in range(8)])
```

結果：

```
saved 29 of 160 errors {'FileNotFoundError': 47, 'UrlRepositoryError': 66}
```

最後に `urls.json` を読むと、ファイルが壊れていた。

```
json.decoder.JSONDecodeError: Extra data: line 1 column 211 (char 210)
```

## 2. 何が起きたか

`save` は「`_load` で読む → 1件足す → `_write` で書く」の3段階でできている。
`_write` は、`urls.json.tmp` に書いてから `os.replace` で `urls.json` に付け替える。

### lost update（160件のうち29件）

プロセス A と B が同じ中身を読み、それぞれ1件足して書くと、あとから書いたほうの中身だけが残る。
先に書いたほうの1件が消える。

### `FileNotFoundError`（47回）

`.tmp` の名前は、どのプロセスでも同じ `urls.json.tmp` である。

1. A が `urls.json.tmp` に書き終え、`os.replace` で `urls.json` に付け替える。`urls.json.tmp` はなくなる
2. B も書き終えたつもりで `os.replace("urls.json.tmp", "urls.json")` を呼ぶ。もうないので `FileNotFoundError`

### ファイルが壊れた（`Extra data`）

1. A が `urls.json.tmp` を開き、長い中身を書いている
2. B が同じ `urls.json.tmp` を開く。`O_TRUNC` で中身を空にし、短い中身を先頭から書く
3. A は、自分が書いていた位置から続きを書く。B の短い中身のうしろに、A の中身の残りがくっつく
4. どちらかが `os.replace` で付け替えると、くっついた中身が `urls.json` になる

T10 の原子的な書き込み（`notes/json-file-holes.md` の1節）は、1つのプログラムが途中で止まる場合を守るためのもの。
2つが同じ `.tmp` に同時に書く場合は守れていなかった。

`UrlRepositoryError`（66回）は、壊れた `urls.json` を、ほかのプロセスが次の `save` で読んだときに出た（T18）。

## 3. `fcntl.flock` でロックを取る

`fcntl.flock(fd, fcntl.LOCK_EX)` は、開いたファイルに「使用中」の印を付ける。
ほかのプロセスやスレッドが同じファイルに `LOCK_EX` を取ろうとすると、印が外れるまで待たされる。
ファイルを閉じると印が外れる。

```python
@contextmanager
def _lock(self) -> Iterator[None]:
    fd = os.open(self._path + ".lock", os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)

def save(self, code: str, url: str) -> None:
    with self._lock():
        data = self._load()
        data[code] = url
        self._write(data)
```

`with self._lock():` の中にいるのは、いつも1つのプロセスかスレッドだけになる。
そのため、読んでから書くまでのあいだに、ほかが書くことはない。
`.tmp` を同時に開くこともない。

## 4. ロックを `urls.json` ではなく `.lock` に取る理由

`urls.json` は、`os.replace` のたびに別のファイルに入れ替わる。
A が古い `urls.json` にロックを取っているあいだに、`os.replace` で新しい `urls.json` ができると、B は新しいほうにロックを取れてしまう。
A と B が別々のファイルにロックを持つので、待たせ合わない。

`.lock` は一度作ったら入れ替えないし、消さない。
消すと、消したあとに別のプロセスが作り直した `.lock` と、前の `.lock` で、ロックが2つに分かれる。

## 5. スレッドどうしでも効く

T11 の HTTP の入口は、リクエストごとにスレッドで動く。
`fcntl.flock` の印は、開いたファイルごとに付く。
`_lock()` は呼ばれるたびに `os.open` で `.lock` を開き直すので、スレッドごとに別々に開いたファイルになり、スレッドどうしでも待たせ合う。
テストでは、8つのスレッドに160件を書かせて確かめた。

## 6. 読むだけのときはロックを取らない

`find` と `find_code` は読むだけなので、ロックを取らない。
`os.replace` は1回の操作でファイルを入れ替えるので、読む側には前の中身か新しい中身のどちらかが見える。
