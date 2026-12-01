---
id: "0006"
title: 「同じ URL」は文字列の完全一致とし、保存先に URL からコードを引く find_code を足す
status: accepted
date: 2026-12-01
layer: usecases
decision: 文字列がまったく同じ URL だけを同じとみなす。UrlRepository に find_code(url) -> str | None を足し、ShortenUrl.execute は新しいコードを作る前にそれで既存のコードを探す。InMemoryUrlRepository.find_code は総当たりで探す
related:
  - src/shortener/usecases.py
  - src/shortener/adapters.py
  - tests/test_usecases_ca.py
  - "0003"
  - "0004"
supersedes:
superseded_by:
---

# 0006 「同じ URL」は文字列の完全一致とし、保存先に URL からコードを引く `find_code` を足す

## 背景

要求3は「同じ URL を2回短縮したら、同じコードを返す」である（T7）。
それまでの `ShortenUrl.execute` は、呼ばれるたびにコード生成器で新しいコードを作っていた。
2回目の呼び出しで「この URL はもう短縮してあり、そのときのコードは何か」を知るには、URL からコードを引く必要がある。
ところが `UrlRepository` には、コードを書き留める `save(code, url)` と、コードから URL を引く `find(code)` しかなかった。
あわせて、`https://example.com` と `https://example.com/` のような表記ゆれを同じ URL とみなすかも決める必要があった。

## 決定

- 「同じ URL」は、文字列がまったく同じときだけとする。表記ゆれは別の URL として扱い、別のコードを返す
- `UrlRepository` に `find_code(url: str) -> str | None` を足す。`find` と同じく、見つからないときは `None` を返す
- `ShortenUrl.execute` は、`Url` で検査したあと、新しいコードを作る前に `find_code` を呼ぶ。見つかればそのコードを返し、生成器は呼ばず、保存もしない
- 見つかったかどうかは `if code is not None:` で確かめる（0004 と同じ理由）
- `InMemoryUrlRepository.find_code` は、`_table.items()` を総当たりで探す

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| 表記ゆれをそろえてから比べる | 末尾の `/`、ホスト名の大文字と小文字、`:443` のような既定のポート番号、クエリの並び順など、決めることが多い。表記ゆれで別のコードになっても、どちらのコードで引いても同じページが開くので、利用者は困らない |
| `ShortenUrl` が `InMemoryUrlRepository._table` を直接見る | `ShortenUrl` が adapters の中身を知ることになる。T10 で JSON ファイル版に替えると `_table` はない |
| `InMemoryUrlRepository` に「URL → コード」の `dict` をもう1つ持つ | 引くのは速いが、`save` で2か所に書き、2つの `dict` の中身をそろえ続ける手間がかかる。保存される URL は少ないので、総当たりで足りる |
| メソッド名を `url_to_code` にする | Green で一度この名前にしたが、`find(code)` と並べたときに、どちらも保存先から引く操作だと読めるよう `find_code` に直した |

## 結果

- 同じ URL を2回短縮すると、2回目は保存先にあるコードが返る。生成器は1回しか呼ばれない
- 保存先を作るときは、`find_code` も書く必要がある。T10 の JSON ファイル版も同じ
- 総当たりが遅くなったら、直すのは `InMemoryUrlRepository.find_code` の中だけで、`ShortenUrl` は変わらない
- のちに T8 でコードを URL のハッシュから作るようにした（0007）。それでも `find_code` は残す。`ShortenUrl` は、渡される生成器が同じ URL に同じコードを返すかどうかを知らないため
- 表記ゆれをそろえたくなったら、あとで URL を整える処理を足す
