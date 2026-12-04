---
id: "0007"
title: コードは固定ソルトを鍵にした URL の HMAC から作り、URL 用 base64 の先頭7文字にする
status: superseded
date: 2026-12-01
layer: adapters
decision: HashCodeGenerator は、アプリ全体で1つの固定ソルトを鍵にして URL の HMAC（SHA-256）を取り、urlsafe base64 の先頭7文字をコードにする。CodeGenerator の約束は generate(url) に変える。コードの衝突は今は手当てしない
related:
  - src/shortener/adapters.py
  - src/shortener/usecases.py
  - tests/test_adapters_ca.py
  - tests/test_usecases_ca.py
  - notes/hmac-and-base64.md
  - notes/special-characters-in-url-and-shell.md
  - notes/truncated-hash-collision.md
  - "0003"
  - "0006"
supersedes:
superseded_by: "0011"
---

# 0007 コードは固定ソルトを鍵にした URL の HMAC から作り、URL 用 base64 の先頭7文字にする

> 2026-12-04、T9c で 0011 に置き換えた。base64 をやめ、HMAC の結果を62進数で書き表して英数字7文字にした。ハッシュの取り方とソルトは 0011 に引き継いだ。

## 背景

テストでは、決まったコードを返す `FixedCodeGenerator` と `SequenceCodeGenerator` を使ってきた。
本番で使うコード生成器を adapters に作るにあたり、次のことを決める必要があった（T8）。

- コードをランダムに作るか、URL から計算して作るか
- 使う文字と、コードの長さ
- 違う URL のコードがぶつかったときにどうするか

## 決定

- コードは URL のハッシュから作る。乱数は使わない。同じ URL からは、いつも同じコードができる
- ハッシュには、アプリ全体で1つの固定のソルトを混ぜる。混ぜ方は標準ライブラリの `hmac`（SHA-256）で、ソルトを鍵にする
- クラス名は `HashCodeGenerator`。ソルトは `__init__` のキーワード引数 `salt`（`str`）で受け取る。本番では T9 の main が渡す
- HMAC の結果（32バイト）を `base64.urlsafe_b64encode` で文字列にし、先頭7文字をコードにする。7は `adapters.py` の定数 `CODE_LENGTH`
- 使う文字は、英大文字・英小文字・数字・`-`・`_` の64種類。7文字で約4.4兆通り
- ハッシュを取るには URL が要るので、`CodeGenerator` の約束を `generate()` から `generate(url: str) -> str` に変える。`ShortenUrl.execute` は、検査を通った URL の文字列を渡す
- 違う URL のコードがぶつかったときの手当ては、今はしない。T12（発展・やらなくてもよい）に回す

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| ランダムに作る（`random` / `secrets`） | 約束 `generate()` を変えずに作れる。ただ、URL から計算する方法を選び、あわせてソルトを扱う経験を積むことにした。乱数のモジュールの選択（`random` は予測できる、`secrets` は予測されにくい）も不要になる |
| 呼ぶたびに新しいランダムなソルトを作る | 同じ URL でも毎回違うコードになり、ハッシュにした意味がなくなる。このやり方は、ソルトを記録ごとに保存するパスワードの保存で使う |
| ソルトを混ぜない | だれでも URL から SHA-256 を計算してコードを作れる。「この URL は短縮されているか」を外から確かめられてしまう |
| `hashlib.sha256((salt + url).encode())` | 仕組みは見えやすい。秘密の鍵とメッセージを組み合わせてハッシュを取るには、そのための標準ライブラリ `hmac` を使うのが定番なので、`hmac` にした |
| 記号 `!#$%&?` を使う | URL の中では `#` がフラグメント、`?` がクエリ、`&` がクエリの区切り、`%` がエンコードの始まりになる。シェルの中では `&` が背景実行、`$` が変数展開、`?` がファイル名のパターン、`#` がコメント、`!` が履歴展開になる。T9 の CLI でも T11 の HTTP でも、コードが正しく届かない |
| `hexdigest()`（16進数） | 使う文字が `0-9` と `a-f` の16種類だけになり、同じ長さで区別できる数が減る |
| 6文字 | 64種類6文字（約687億通り）でも、10万件で約7%の確率でどこかがぶつかる。7文字なら約0.11% |
| ぶつかったら作り直す | ハッシュは同じ URL からいつも同じコードを作るので、作り直しても同じコードになる。手当てには別のやり方が要る |

## 結果

- `FixedCodeGenerator` と `SequenceCodeGenerator` の `generate` も、引数 `url` を受け取る形になった。受け取った `url` は使わない
- `HashCodeGenerator` のテストは、コードの中身を決め打ちせず、長さ・使っている文字・同じ URL で同じコード・違う URL で違うコード・違うソルトで違うコードの5つを確かめる
- ソルトを知らない人は、URL からコードを計算できない
- 違う URL のコードがぶつかると、今の `InMemoryUrlRepository.save` は `self._table[code] = url` なので、前に保存した URL が上書きされて消える。この章の件数ならまず起きないとみなしている
- およそ64個に1個のコードは `-` で始まる。T9 の CLI でコードを引数として受け取ると、`argparse` などがオプションと間違える（notes/special-characters-in-url-and-shell.md）。T9a では手当てを決めず、T9c に回した
- ソルトは、main が環境変数 `SHORTENER_SALT` から読むと T9 の打ち合わせで決めた（作るのは T9b）。ソルトを変えると、同じ URL から違うコードができる。すでに配ったコードとの対応は、保存先に書き留めてあるので消えない
