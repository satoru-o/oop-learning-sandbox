---
id: "0011"
title: コードは固定ソルトを鍵にした URL の HMAC を62進数で書き表し、英数字7文字にする
status: accepted
date: 2026-12-04
layer: adapters
decision: HashCodeGenerator は、0007 と同じく固定ソルトを鍵にして URL の HMAC（SHA-256）を取る。その32バイトを int.from_bytes で1つの整数にし、62で割った余りを7回取って A-Z a-z 0-9 の62文字に当てはめ、コードにする。base64 は使わない。記号がないので、- で始まるコードを argparse がオプションと読むことはなくなり、Cli は変えない
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - notes/base62-code-from-hmac.md
  - notes/special-characters-in-url-and-shell.md
  - notes/truncated-hash-collision.md
  - "0007"
  - "0009"
supersedes: "0007"
superseded_by:
---

# 0011 コードは固定ソルトを鍵にした URL の HMAC を62進数で書き表し、英数字7文字にする

## 背景

0007 では、HMAC の結果32バイトを `base64.urlsafe_b64encode` で文字にし、先頭7文字をコードにした。
使う文字は英大文字・英小文字・数字・`-`・`_` の64種類で、およそ64個に1個のコードが `-` で始まる。

`Cli` は `argparse` で引数を読む（0009）。
`-` で始まるコードを `resolve` に渡すと、`argparse` がオプションとして読み、次のようになった（T9c）。

```
$ ... shortener.main resolve -4aV1sS
usage: shortener resolve [-h] code
shortener resolve: error: the following arguments are required: code
（終了コード 2）
```

`-h` で始まるコード（`-hAbcde` など）では、エラーにならずにヘルプを出し、終了コード 0 で終わった。
スクリプトから呼ぶと、URL の代わりにヘルプの文章を受け取ってしまう。

シェルは `-4aV1sS` をそのまま `Cli` に渡している。
読み間違えているのは `Cli` の中の `argparse` で、`!#$%&?` のようにシェルが値を変えてしまう記号とは、原因の場所が違う。

## 決定

- ハッシュの取り方は 0007 のまま。アプリ全体で1つの固定ソルトを鍵にして、URL の HMAC（SHA-256）を取る。クラス名 `HashCodeGenerator`、`__init__` のキーワード引数 `salt`、約束 `generate(url: str) -> str` も変えない
- HMAC の結果32バイトを `int.from_bytes(..., "big")` で1つの整数にする
- その整数を62で割った余りを、下の桁から7回取る。余り（0〜61）を、`A-Z a-z 0-9` の62文字の並びの何文字目かとして使い、7文字のコードにする
- 62文字の並びは `adapters.py` の定数 `CODE_CHARS`。7は 0007 と同じく定数 `CODE_LENGTH`
- base64 は使わない
- 7文字で約3.5兆通り（64種類のときは約4.4兆通り）
- `Cli` は変えない

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| A1. `_build_parser` で、`resolve` のサブパーサーに `prefix_chars="+"` を渡す | `-` で始まる引数を値として読めるようになる。そのかわり `resolve` のヘルプが `+h` になり、利用者がまず思いつかない |
| A2. `Cli.run` が `resolve` の後ろに `--` を差し込んでから `parse_args` に渡す | `argparse` の読み方を、`run` が裏で書き換えることになる |
| A3. `code` を `nargs=argparse.REMAINDER` にする | 試したところ、`-` で始まる引数は受け取れなかった。引数なしや2つでも通ってしまった |
| B. 利用者に `resolve -- -4aV1sS` と `--` を打ってもらう | Unix の作法としては正しく、コードも変えなくてよい。ただ、利用者が毎回気をつけることになる。動画をダウンロードする CLI の `yt-dlp` は、`-` で始まる YouTube の動画 ID にこの方法をとっている |
| C. 先頭が `-` のコードを作らないようにする | 先頭だけを特別扱いする規則になる。D や採用した案と同じく `HashCodeGenerator` を直すことになるので、「`-` を使わない」ほうを考えた |
| D. base64 にした文字列から `-` を取り除き、63種類の文字にする | ユーザーが Green で、`[:CODE_LENGTH]` で7文字を切り出してから `replace("-", "")` で `-` を消した。切り出した7文字に `-` があると6文字以下になった（notes/base62-code-from-hmac.md）。`-` を消してから切り出せば7文字になり、ぶつかりやすさも63種類で均等に作ったときと変わらない。ただ、「base64 で出してから `-` を消す」のは後始末に見えるので、最初から使う文字を決めて書き表すほうにした |
| `-` を別の文字に置き換える | 7文字は保たれる。置き換え先の文字だけがほかの文字の2倍の割合で出るので、少しぶつかりやすくなる |
| 63種類（`_` を残す） | `_` は URL にもシェルにも `argparse` にも引っかからないが、短縮 URL のコードは英数字62文字で作るのが定番なので、記号を1つも使わないほうにした |
| クラス名を `HmacCodeGenerator` にする | `generate` は「HMAC を取る」と「32バイトを文字にする」の2段で、変わるのは2段目だけ。HMAC はハッシュの一種で、0007 で `HashCodeGenerator` と決めた理由は崩れていない |

## 結果

- `HashCodeGenerator` が返すコードは、英大文字・英小文字・数字の7文字だけになった。URL でも、シェルでも、`argparse` でも、そのまま書ける
- `SHORTENER_SALT=dev-salt` で `https://example.com/17` を短縮すると、0007 の作り方では `-4aV1sS` だったのが `NXYycAb` になった。`dev-salt` で20000個の URL を試すと、英数字7文字でないコードは0個だった
- 同じ URL とソルトでも、0007 の作り方とは違うコードになる。保存先はまだ `InMemoryUrlRepository` なので、配ってしまったコードはない
- 使う文字のテストは `[A-Za-z0-9]+` で確かめる。7文字のテストは、1つの URL で確かめていたのを100個の URL で確かめる形に直した。1つの URL のコードにはたまたま `-` が入っていなかったので、D の Green の6文字のコードを見逃していたため
- ぶつかる確率は、10万件で約0.14%（64種類のときは約0.11%）。この章の件数なら、まずぶつからないとみなすのは変わらない（notes/truncated-hash-collision.md）
- 0007 のうち、ハッシュの取り方・ソルト・約束 `generate(url)`・衝突を手当てしないことは、この ADR に引き継いだ
