---
id: "0012"
title: JsonFileUrlRepository は SHORTENER_DATA_FILE のパスに {"コード": "URL"} を書き、呼ばれるたびにファイルを読む
status: accepted
date: 2026-12-05
layer: adapters
decision: 保存先 JsonFileUrlRepository は __init__ のキーワード引数 path（str）でパスを受け取り、ファイルがなければ {} を書いて作る。save / find / find_code は呼ばれるたびに _load() でファイルを読む。中身は InMemoryUrlRepository._table と同じ {"コード": "URL"}。パスは main が環境変数 SHORTENER_DATA_FILE から読み、設定されていないか空なら SHORTENER_SALT と同じく終了コード 1 で止まる。UrlRepository（Protocol）と usecases は変えない
related:
  - src/shortener/adapters.py
  - src/shortener/main.py
  - tests/test_adapters_ca.py
  - tests/test_usecases_ca.py
  - README.md
  - notes/json-file-read-write.md
  - notes/json-file-holes.md
  - "0003"
  - "0010"
  - "0013"
supersedes:
superseded_by:
---

# 0012 `JsonFileUrlRepository` は `SHORTENER_DATA_FILE` のパスに `{"コード": "URL"}` を書き、呼ばれるたびにファイルを読む

## 背景

T9b までの保存先は `InMemoryUrlRepository` だった。
`InMemoryUrlRepository` は `dict` で覚えるので、プログラムを終えると中身が消える。
シェルで `shorten` と `resolve` を別々に打つと、それぞれ別のプログラムとして動くため、`shorten` で書き留めた URL は `resolve` から見えなかった。

T10 では、JSON ファイルで覚える保存先 `JsonFileUrlRepository` を作る。
確かめたいことは「保存先を替えても usecases は変わらない」である（0003）。

作る前に、次のことを決める必要があった。

- ファイルのパスをどこで決め、だれが `JsonFileUrlRepository` に渡すか
- パスを `str` で受け取るか `pathlib.Path` で受け取るか
- ファイルがないときに、いつ作るか
- ファイルをいつ読むか

## 決定

- `JsonFileUrlRepository` は、`InMemoryUrlRepository` と同じ `save` / `find` / `find_code` を持つ。`UrlRepository`（Protocol）は変えない
- パスは `__init__` のキーワード引数 `path`（`str`）で受け取る。環境変数から読んだ値は `str` なので、そのまま渡せる
- パスは、main が環境変数 `SHORTENER_DATA_FILE` から読む。設定されていないか空なら、`SHORTENER_SALT` と同じく `create_cli()` が `ValueError` を投げ、終了コード 1 で止まる（0010）
- ファイルがなければ、`__init__` で中身 `{}` のファイルを作る。`save` / `find` / `find_code` を呼ぶときには、ファイルがあることを事前条件にする
- 中身は `InMemoryUrlRepository._table` と同じ `{"コード": "URL"}` にする
- `save` / `find` / `find_code` は、呼ばれるたびに `_load()` でファイルを読む
- `open` には `encoding="utf-8"` を書く。`json.dump` の `ensure_ascii` は既定の `True` のままにする。日本語は `\uXXXX` で書かれる
- 暗号化はしない。機密の情報を保存しないため。クラウドに置くなら、保存先のサービスが暗号化する

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| パスを `main.py` に定数で書く | 動かす場所ごとにパスが違う。Lambda なども含め、パスは環境変数で渡すのがふつう |
| パスを `src` の中に置く | `src` は git で管理しているので、データがコミットに混ざる。Linux のアプリのデータは、XDG Base Directory の決まりで `$XDG_DATA_HOME/<アプリ名>/`（設定されていなければ `~/.local/share/<アプリ名>/`）に置くのがふつう |
| `SHORTENER_DATA_FILE` がなければ、XDG の `~/.local/share/shortener/urls.json` を使う | `SHORTENER_SALT` と同じく、設定されていなければ止める形にそろえた |
| パスを `pathlib.Path` で受け取る | 環境変数から読んだ値は `str` なので、`str` のほうが渡しやすい。扱いが面倒になったら変える |
| ファイルを最初の `save` まで作らない | `find` / `find_code` のたびに「ファイルがないとき」を考えることになる。`__init__` で作れば、ほかのメソッドはファイルがある前提で書ける |
| `__init__` で作るファイルを空にする | 空のファイルは JSON として正しくない。`json.load` が `json.JSONDecodeError: Expecting value: line 1 column 1 (char 0)` を投げる |
| `__init__` で1回だけ読み、あとは `self._table` で引く | ほかのプログラムがあとから書いた分が見えない。`shorten` を打っているあいだに別の `shorten` が書いた URL を、`find_code` が見落とす |
| ユーザーが Green で書いた形：`save` を、いつも `{}` を返す `_create_tmp_table()` から始める | `save` のたびに前の分が消える。前の中身を `_load()` で読んでから1件足す形にした |

## 結果

- `test_JSONファイルの保存先で短縮したコードで別のプログラムから元のURLを取り出せる` が、`usecases.py` を1行も変えずに通った。`ShortenUrl` と `ResolveUrl` に、同じパスの別々の `JsonFileUrlRepository` を渡して確かめている
- シェルで `shorten https://example.com/very/long/path` を打つと `E8YKd3Q` が出て、別に起動した `resolve E8YKd3Q` で元の URL が出る。T9a から持ち越していた「`resolve` から見えない」が解決した
- ファイルの中身は `{"E8YKd3Q": "https://example.com/very/long/path"}` になる
- 呼ばれるたびに全部を読むので、件数が増えると遅くなる。この章の件数なら問題にしない
- 次の場面ではトレースバックが出る。T10 で確かめたいことの外なので、チケットに積んだ
  - `SHORTENER_DATA_FILE` のディレクトリがない（T17）
  - ファイルが壊れていて JSON として読めない（T18）
- 2つの `shorten` が同時に動くと、片方の書いた1件が消える（lost update）。呼ばれるたびに読んでも防げない。T14 に積んだ
- ファイルの権限を `600` にすること（T15）と、`resolve` のときに HMAC を計算し直して書き換えを見つけること（T16）も積んだ
