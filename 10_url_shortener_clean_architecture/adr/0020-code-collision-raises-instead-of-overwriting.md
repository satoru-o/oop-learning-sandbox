---
id: "0020"
title: 作ったコードが違う URL ですでに使われていたら、上書きせずに CodeCollisionError を投げる
status: accepted
date: 2026-12-07
layer: usecases
decision: ShortenUrl.execute は find_code で見つからなかった URL について generate でコードを作ったあと、find(code) で確かめる。見つかれば domain の CodeCollisionError(code) を投げ、保存しない。Cli.run の shorten がメッセージと終了コード 1 に変える。コードを長くするなどの逃げ道は作らない
related:
  - src/shortener/domain.py
  - src/shortener/usecases.py
  - src/shortener/cli.py
  - tests/test_usecases_ca.py
  - tests/test_cli_ca.py
  - notes/truncated-hash-collision.md
  - "0006"
  - "0011"
  - "0019"
supersedes:
superseded_by:
---

# 0020 作ったコードが違う URL ですでに使われていたら、上書きせずに `CodeCollisionError` を投げる

## 背景

コードは URL の HMAC を62進数7文字にしたもので、違う URL が同じコードになることがある。
10万件のうちどこかがぶつかる確率は約0.14%（`notes/truncated-hash-collision.md`）。

`ShortenUrl.execute` はぶつかったときも `save` していたので、前の URL が黙って上書きされていた。
前のコードを配った相手は、`resolve` で別の URL にたどり着く。
T16 のあとは、上書きされた組は計算が合わないので `UrlTamperedError` になる。

ハッシュから作るので、作り直しても同じコードになる。

## 決定

- domain の `domain.py` に `CodeCollisionError` を足す。「1つのコードは1つの URL にだけ使う」はコードと URL の組についての決まり（0019 の `UrlTamperedError` と同じ）
- `ShortenUrl.execute` は、`generate` のあと `self._repository.find(code)` で確かめる。`None` でなければ `CodeCollisionError(code)` を投げ、保存しない
- `find_code` で見つからなかったあとなので、`find(code)` で見つかるのは違う URL
- `Cli.run` の `shorten` は `コードがほかの URL と重なりました: <コード>` を標準エラー出力に出して 1 を返す
- ぶつかった URL は、短縮できないままにする

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| ぶつかったら、URL に回数を足してハッシュを取り直す | `resolve` のとき（0019）に、何回目で作ったコードかがわからず、計算し直して確かめられない |
| ぶつかったときだけ、コードを1文字長くする | 0019 の確かめ方を、長さごとに変える必要がある。0.14% のために仕組みを増やさない |
| 黙って上書きする（これまで） | 前のコードを配った相手が、知らないうちに別の URL にたどり着く |
| `UrlRepository.save` が、もうあるコードなら例外を投げる | 保存先ごとに同じ確かめ方を書くことになる。ぶつかったかどうかは、コードの決まりなので usecases で確かめる |

## 結果

- いつも `"abc123"` を返す生成器で2つの URL を短縮すると、2回目は `CodeCollisionError` になり、1つ目の URL は残った
- 本物の `HashCodeGenerator` でぶつかる組を探すには数百万件の計算が要るので、シェルでは確かめていない
- `find(code)` と `save` のあいだに、ほかのプログラムが同じコードで違う URL を書くと、確かめをすり抜ける。同じ瞬間にぶつかる2つの URL を短縮する確率はとても低いので、T14 でも扱わない
