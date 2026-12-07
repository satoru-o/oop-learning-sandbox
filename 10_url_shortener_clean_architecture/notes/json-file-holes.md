---
title: JSON ファイルの保存先の穴（半分だけの書き込み・lost update・書き換え）
date: 2026-12-05
topic: security
summary: "利用者が shorten に渡した URL は JSON ファイルに書かれ、別に起動した resolve が読んで端末に出す。この経路の穴を5つ挙げた。半分だけ書かれたファイルは、.tmp に書いてから os.replace で付け替えて防ぐ（T10）。2つの shorten が同時に動くと、違う URL の1件が消える lost update は、原子的に書いても防げない（T14）。ほかの利用者による書き換えはファイルの権限 600 で防ぐ（T15）。持ち主による書き換えは防げないが、コードが HMAC(ソルト, URL) なので、resolve のときに計算し直せば見つけられる（T16）。ディレクトリがないときと壊れたファイルはトレースバックになる（T17・T18）"
related:
  - src/shortener/adapters.py
  - TICKETS.md
  - adr/0012-json-file-repository-path-from-env-and-read-each-call.md
  - adr/0013-atomic-write-with-tmp-file-and-os-replace.md
  - adr/0011-code-as-base62-of-hmac.md
  - notes/json-file-read-write.md
  - notes/injection-through-input.md
---

# JSON ファイルの保存先の穴（半分だけの書き込み・lost update・書き換え）

T10 の打ち合わせで、利用者の入力がどこへ流れ着くかを追った。
利用者が `shorten` に渡した URL の文字列は、`Url` の検査を通ったあと JSON ファイルに書かれる。
次に別のプログラムとして起動した `resolve` が、そのファイルから読み、標準出力（端末）に出す。

この経路で考えられる穴を挙げ、T10 でふさぐもの、別チケットに積むもの、やらないものに分けた。

| 穴 | どうしたか |
| --- | --- |
| 書いている途中で止まり、半分だけのファイルが残る | T10 でふさいだ（1節） |
| 2つの `shorten` が同時に動き、片方の1件が消える | T14 に積んだ（2節） |
| ほかの利用者がファイルを書き換える | T15 に積んだ（3節） |
| 持ち主がファイルを書き換える | 防げない。見つける方法を T16 に積んだ（3節） |
| ディレクトリがない・ファイルが壊れている | T17・T18 に積んだ（4節） |
| ファイルの中身を盗み見られる（暗号化） | やらない。機密の情報を保存しないため |

## 1. 半分だけ書かれたファイル

`open(path, "w")` は、開いた瞬間にファイルの中身を空にする（`notes/json-file-read-write.md` の1節）。
そのあと書いている途中で失敗すると、半分だけのファイルが残る。

`json.dump` は、JSON にできない値に出会うと、それまでの分をファイルに書いてから `TypeError` を投げる。
Claude のシェルで試した。

```python
with open("p.json", "w") as f:
    json.dump({"abc123": "https://example.com", "bad": object()}, f)
# TypeError: Object of type object is not JSON serializable
```

ファイルに残った中身：

```
{"abc123": "https://example.com", "bad": 
```

これは JSON として読めないので、次の `find` が `json.JSONDecodeError` で落ちる。
T10 のテスト `test_JSONファイルの保存先は書き込みの途中で失敗しても前の中身が残る` は、この動きを使って「途中で失敗する `save`」を作っている。

### 防ぎ方：別のファイルに書いてから、名前を付け替える

1. 本物とは別の名前のファイル（`urls.json.tmp`）に、新しい中身を全部書く
2. 書き終わったら、`os.replace("urls.json.tmp", "urls.json")` で名前を付け替える

`os.replace(元, 先)` は、`元` のファイルの名前を `先` に変える。`先` がすでにあれば上書きする。
同じディスクの中なら、OS はこの付け替えを1回の操作で行う。
そのため、ほかのプログラムが `urls.json` を開くと、必ず前の中身か新しい中身のどちらかが見える。

- 手順1の途中で止まった場合：壊れるのは `.tmp` だけで、本物は前の中身のまま残る
- 手順2は1回の操作なので、途中で止まることがない

`.tmp` は本物と同じディレクトリに作る。
`/tmp` など別のディスクにあると、`os.replace` は `OSError` を投げる。

### テストで確かめられること、確かめられないこと

T10 のテストで確かめられるのは、「`save` が例外で失敗したときに、ファイルが壊れない」ことまでである。

先に `json.dumps` で JSON の文字列を作り切ってから、本物のファイルを `"w"` で開いて書く形でも、このテストは通る。
`TypeError` はファイルを開く前に出るからである。
しかし、この形でファイルへ書いている最中にプログラムが強制終了されると、半分だけのファイルが残る。
この場面はテストでは作れないので、コードを読んで確かめた。

## 2. lost update：2つの `shorten` が同時に動く

ユーザーは最初、「`shorten` を同時に実行しても、同じ URL なら同じコードになるのでは」と考え、どういう場面かがわからなかった。
同じ URL なら、たしかに何も起きない。
困るのは、違う URL を同時に短縮したときである。

| 項目 | 場面 |
| --- | --- |
| だれが | 利用者 A と利用者 B（または、1人がスクリプトで並列に実行） |
| いつ | ほぼ同じ瞬間 |
| どこで | 同じマシンで、同じ `urls.json` を使っている |
| 何を | A は `https://a.example.com`、B は `https://b.example.com` を `shorten` |
| どうなる | 下の順番で動くと、A の1件が消える |

1. A の `JsonFileUrlRepository.save` がファイルを読む → `{"x": ...}`
2. B の `JsonFileUrlRepository.save` もファイルを読む → `{"x": ...}`
3. A が `aaa` を足して書く → `{"x": ..., "aaa": ...}`
4. B が `bbb` を足して書く → `{"x": ..., "bbb": ...}`。B が読んだ中身には `aaa` がないので、A の1件が消える

A の画面には `aaa` が出ている。
それなのに、あとで `resolve aaa` を打つと `コードが見つかりません: aaa` になる。
これを lost update（更新の消失）という。

1節の原子的な書き込みでは防げない。
3と4の書き込みは、どちらも最後まで終わっているからである。
「読んでから書くまでのあいだに、ほかのプログラムが書かないようにする」必要があり、トランザクションの設計になる。

T14 で8つのプロセスに同時に書かせると、lost update だけでなく、1節の原子的な書き込みも崩れた（`notes/file-lock.md`）。
T14 で、`save` のあいだ `.lock` にロックを取るようにした（ADR 0021）。

CLI では、人が手で2つ同時に打つことはまずない。
この問題が本当に起きるのは、T11 の HTTP の入口で、2つのリクエストを同時に受けるときである。
T14 に積んだ。

## 3. ファイルの書き換え

ユーザーは「IDE でいくらでも書き換えられるので、防ぎようがないのでは。経路を制限できるのか」と考えた。

### ほかの利用者による書き換えは、ファイルの権限で防げる

ファイルを書き換えられるのは、そのファイルに書き込み権限がある人である。
`urls.json` の権限を `600`（持ち主だけが読み書きできる）にすれば、同じマシンのほかの利用者は書き換えられない。
T15 に積んだ。

持ち主本人と root は書き換えられる。そこは権限では防げない。

### 持ち主による書き換えは、HMAC を計算し直せば見つけられる

ユーザーが気づいた。
コードは、ソルトを鍵にした URL の HMAC から作っている（ADR 0011）。
そのため、`resolve` のときにもう一度計算すれば、書き換えを見つけられる。

- 攻撃者が `urls.json` の `abc1234` の URL を `https://evil.example.com` に書き換える
- `resolve abc1234` のときに `generate("https://evil.example.com")` を計算すると、`abc1234` にならない
- コードと URL が合わないので、書き換えられたとわかる

ソルトを知らない攻撃者は、計算の合うコードと URL の組を作れない。
HMAC（Hash-based Message Authentication Code）の Authentication は「本物かどうかを確かめる」という意味で、HMAC はこの確かめ方のための仕組みである。

これをやるには、`ResolveUrl` がコード生成器を受け取る必要があり、usecases が変わる。
T10 は「保存先を替えても usecases は変わらない」ことを確かめるチケットなので、T16 に分けた。

### 書き換えで、検査を通っていない文字列が端末に出る

`Url` の検査は `shorten` のときにしか通らない。
ファイルを書き換えれば、検査を通っていない文字列（ESC などの制御文字）を `resolve` の出力に出せる（`notes/injection-through-input.md`）。
T16 で書き換えは見つけられるようになる。
`shorten` から正規に入った制御文字は、T13 でふさぐ。

## 4. ディレクトリがない・ファイルが壊れている

Claude のシェルで試したら、どちらもトレースバックが出た。

`SHORTENER_DATA_FILE` のディレクトリがないとき（`SHORTENER_DATA_FILE=.../nodir/urls.json`）：

```
FileNotFoundError: [Errno 2] No such file or directory: '.../nodir/urls.json.tmp'
```

`__init__` の `_write` が、`.tmp` を作れずに落ちる。
XDG の `~/.local/share/shortener/` は、最初は存在しないので、ここに当たる。

ファイルが壊れているとき（中身が `{"abc`）：

```
json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 2 (char 1)
```

どちらも終了コードは 1 になるので、スクリプトから見れば失敗だとわかる。
ただ、利用者にはトレースバックがそのまま見える。
T10 で確かめたいことの外なので、T17 と T18 に積んだ。
