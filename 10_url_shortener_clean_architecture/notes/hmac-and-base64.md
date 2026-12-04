---
title: HMAC と base64 で URL から短いコードを作る
date: 2026-12-01
topic: python
summary: "ハッシュは入力から決まった長さのバイト列を作る計算で、HMAC はそれに秘密の鍵を混ぜる。str を encode して bytes にし、hmac.new(...).digest() で32バイトを得て、base64.urlsafe_b64encode で英数字と - _ の並びにし、decode して str に戻してから切り出す"
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - adr/0007-code-from-hmac-with-fixed-salt.md
  - adr/0011-code-as-base62-of-hmac.md
  - notes/base62-code-from-hmac.md
---

# HMAC と base64 で URL から短いコードを作る

> T9c（0011）で、`HashCodeGenerator` は base64 をやめ、HMAC の結果を62進数で書き表すようになった。ハッシュと HMAC の話（1〜3節、4節の①②、5節の `str.encode()` と `bytes.decode()`）は今もそのまま使える。62進数の作り方は notes/base62-code-from-hmac.md にある。

## 1. ハッシュとは

ハッシュ関数は、どんなに長い入力を受け取っても、決まった長さのバイト列を返す計算である。
SHA-256 は、いつも32バイトを返す。

ハッシュ関数には、次の3つの性質がある。

- 同じ入力からは、いつも同じ結果が出る
- 入力が1文字違うだけで、結果はまるで別物になる
- 結果から入力を逆算することはできない

## 2. HMAC とは

HMAC は、ハッシュの計算に**秘密の鍵**を混ぜる方法である。
同じ入力でも、鍵が違えば結果が変わる。
鍵を知らない人は、入力がわかっていても結果を計算できない。

Python では、標準ライブラリの `hmac` で計算する。

```python
hmac.new(鍵, 入力, "sha256")
```

鍵と入力を文字列としてつなげてから `hashlib.sha256` にかける方法でも、鍵を混ぜることはできる。
秘密の鍵とメッセージを組み合わせてハッシュを取るときは、そのために作られた `hmac` を使うのが定番である。

## 3. ソルトとペッパー

ハッシュに混ぜる値には、使い方の違う2種類がある。

| 呼び名 | 作り方 | どこに置くか | 同じ入力の結果 | 使う場面 |
| --- | --- | --- | --- | --- |
| ソルト | 記録ごとに新しいランダムな値を作る | 記録と一緒に保存先へ書き留める | 記録ごとに変わる | パスワードの保存。同じパスワードの人がいても、保存される値が別々になる |
| ペッパー | アプリ全体で1つの値をずっと使う | 保存先とは別の場所に秘密として置く | いつも同じ | 本章のコード作り。同じ URL からいつも同じコードを作りつつ、外の人には計算させない |

本章のコード `HashCodeGenerator` の引数は `salt` という名前だが、使い方はペッパーのほうである。
記録ごとに新しいソルトを作ると、同じ URL でも毎回違うコードになり、ハッシュにした意味がなくなる。

## 4. 1段ずつ動かす

鍵を `"my-key"`、入力を `"hello"` にして、Python の対話モードで動かした結果を示す。

### ① 文字列を `bytes` に変える

```python
>>> import base64, hmac
>>> key = "my-key".encode()
>>> key
b'my-key'
>>> msg = "hello".encode()
```

`hmac` は `str` を受け取らない。`str.encode()` で `bytes` に変える。先頭に `b` が付いた値が `bytes` である。

### ② HMAC を計算する

```python
>>> h = hmac.new(key, msg, "sha256")
>>> d = h.digest()
>>> len(d)
32
>>> d[:8]
b'\xedb\xffg~$N\xe9'
```

`hmac.new` が返すのは、計算を受け持つ HMAC のオブジェクトである。ハッシュの結果そのものではない。
結果は `.digest()` で `bytes` として取り出す。32バイトのほとんどは、文字として読めないバイトである。

### ③ 読める文字に変える

```python
>>> b = base64.urlsafe_b64encode(d)
>>> b
b'7WL_Z34kTums-cn5cZZnR4Cmo6zHANEjolUEKu4wAyc='
```

base64 は、どんなバイト列も、64種類の文字だけの並びに変える。
`urlsafe_b64encode` が使う64種類は、英大文字・英小文字・数字・`-`・`_` である。
末尾の `=` は、長さを4文字の倍数にそろえるための詰め物である。
戻り値はまだ `bytes` である。

### ④ `str` に戻して切り出す

```python
>>> s = b.decode()
>>> s[:7]
'7WL_Z34'
```

`bytes.decode()` で `str` に戻し、先頭の7文字を取る。先頭だけを取るので、末尾の `=` は入らない。

### ⑤ 鍵や入力を変える

```python
>>> base64.urlsafe_b64encode(hmac.new(b"other-key", msg, "sha256").digest()).decode()[:7]
'0SqGPqP'
>>> base64.urlsafe_b64encode(hmac.new(key, b"hello!", "sha256").digest()).decode()[:7]
'axfd9m9'
```

鍵を変えても、入力を1文字足しても、まるで違うコードになる。

## 5. 2種類の encode と decode

この手順には、`encode` と `decode` という名前のものが2組出てくる。向きを取り違えやすい。

| 呼び出し | 受け取るもの | 返すもの | 何をするか |
| --- | --- | --- | --- |
| `str.encode()` | `str` | `bytes` | 文字を UTF-8 のバイト列にする |
| `bytes.decode()` | `bytes` | `str` | UTF-8 のバイト列を文字に戻す |
| `base64.urlsafe_b64encode(...)` | 任意の `bytes` | base64 の文字が並んだ `bytes` | バイト列を64種類の文字の並びに**変える** |
| `base64.urlsafe_b64decode(...)` | base64 の文字が並んだ `bytes` か `str` | 元の `bytes` | 64種類の文字の並びを元のバイト列に**戻す** |

T8 の Green では、③で `urlsafe_b64encode` の代わりに `urlsafe_b64decode` を書いた。
HMAC の生のバイト列は base64 の文字の並びではないので、`binascii.Error`（「base64 の文字列として読めない」というエラー）になった。

## 6. base64 は先頭から3バイトずつ変換する

base64 は、バイト列を先頭から3バイトずつ区切り、3バイトを4文字に変える。
32バイトの HMAC は、44文字（最後の1文字は `=`）になる。

それぞれの4文字は、対応する3バイトだけから決まる。先頭7文字は、先頭6バイトだけで決まる。
そのため、`.digest()` を先に `[:8]` で切ってから base64 にしても、丸ごと base64 にしても、先頭7文字は同じになる。

```python
>>> base64.urlsafe_b64encode(d).decode()[:7]
'7WL_Z34'
>>> base64.urlsafe_b64encode(d[:8]).decode()[:7]
'7WL_Z34'
```

## 7. `hexdigest()` との違い

`.hexdigest()` は、結果を `ed62ff677e...` のような16進数の文字列で返す。
使う文字は `0-9` と `a-f` の16種類である。
同じ7文字でも、16種類なら約2.7億通り、64種類なら約4.4兆通りを区別できる。
本章は短いコードで多くの URL を区別したいので、`.digest()` と base64 の組み合わせを使う。
