---
id: "0013"
title: JSON ファイルは同じディレクトリの .tmp に書き終えてから、os.replace で本物の名前に付け替える
status: accepted
date: 2026-12-05
layer: adapters
decision: JsonFileUrlRepository._write は、<パス>.tmp に json.dump で書き終えてから os.replace(tmp_path, self._path) で付け替える。__init__ と save の両方が _write を使う。save が途中で失敗しても、本物のファイルは前の中身のまま残る。.tmp は本物と同じディレクトリに作る。lost update はこの方法では防げないので T14 に積んだ
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - notes/json-file-read-write.md
  - notes/json-file-holes.md
  - "0012"
supersedes:
superseded_by:
---

# 0013 JSON ファイルは同じディレクトリの `.tmp` に書き終えてから、`os.replace` で本物の名前に付け替える

## 背景

T10 の打ち合わせで、「書き込みは原子的にする」と決めた。
`save` が途中で失敗しても、ファイルが半分だけ書かれた状態で残らないようにするためである。

`open(path, "w")` は、開いた瞬間にファイルの中身を空にする。
`json.dump` は、JSON にできない値に出会うと、それまでの分をファイルに書いてから `TypeError` を投げる。
Claude のシェルで、`{"abc123": "https://example.com", "bad": object()}` を `json.dump` したら、ファイルに `{"abc123": "https://example.com", "bad": ` が残った。
このファイルは JSON として読めないので、次の `find` が `json.JSONDecodeError` で落ちる。

ユーザーが Green で書いた最初の `save` は、`"w"` で本物のファイルを直接開いて `json.dump` していた。

## 決定

- `JsonFileUrlRepository._write(data)` を作り、`__init__`（ファイルを作るとき）と `save` の両方から使う
- `_write` は次の順で書く
  1. `self._path + ".tmp"` を `"w"` で開き、`json.dump` で新しい中身を全部書く
  2. `os.replace(tmp_path, self._path)` で、`.tmp` の名前を本物の名前に付け替える
- `.tmp` は本物と同じディレクトリに作る

`os.replace` は、同じディスクの中なら名前の付け替えを OS の1回の操作で行う。
ほかのプログラムが本物のファイルを開くと、必ず前の中身か新しい中身のどちらかが見え、半分だけの状態は見えない。
手順1の途中で止まった場合に壊れるのは `.tmp` だけで、本物のファイルは前の中身のまま残る。

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| ユーザーが Green で書いた形：本物のファイルを `"w"` で開いて `json.dump` する | 開いた瞬間に中身が消え、`json.dump` が途中で失敗すると半分だけのファイルが残る |
| 先に `json.dumps` で JSON の文字列を作り切ってから、本物のファイルを `"w"` で開いて書く | `TypeError` はファイルを開く前に出るので、T10 のテストは通る。ただ、ファイルへ書いている途中でプログラムが強制終了されると、半分だけのファイルが残る |
| `.tmp` を `/tmp` など別の場所に作る | 別のディスクだと、付け替えではなくコピーになり原子的でない。`os.replace` は `OSError` を投げる |
| `os.replace` の前に `f.flush()` と `os.fsync(f.fileno())` でディスクまで書き出させる | 電源が落ちる場面まで守れるが、T10 のテストでは確かめられない。この章では入れない |

## 結果

- `test_JSONファイルの保存先は書き込みの途中で失敗しても前の中身が残る` が通る。`save("bad", object())` が `TypeError` を投げたあとでも、新しく作ったインスタンスの `find("abc123")` が URL を返す
- このテストで確かめられるのは、「`save` が例外で失敗したときにファイルが壊れない」ことまで。書き込みの途中でプログラムが強制終了される場面は、テストではなくコードを読んで確かめた
- 書き込みが終わったあと、`.tmp` のファイルは残らない（シェルで確かめた）
- 2つの `shorten` が同時に動いたときに、片方の書いた1件が消える問題（lost update）は防げない。2つの書き込みはどちらも最後まで終わっていて、あとから付け替えたほうが前の1件を含んでいないため。T14 に積んだ
- `SHORTENER_DATA_FILE` のディレクトリがないと、`.tmp` を作れずに `FileNotFoundError: ... urls.json.tmp` になる。T17 に積んだ
