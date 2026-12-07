---
id: "0018"
title: 表示できない文字の入った URL は Url が断り、Cli はエラーメッセージの表示できない文字を書き換えて出す
status: accepted
date: 2026-12-07
layer: domain
decision: Url.__post_init__ は self.value.isprintable() が False なら InvalidUrlError を投げる。半角空白と日本語は通す。Cli は例外のメッセージを _printable に通し、isprintable() が False の文字を unicode_escape の書き方（\x1b など）に変えて標準エラー出力に出す。resolve の標準出力の URL は書き換えない
related:
  - src/shortener/domain.py
  - src/shortener/cli.py
  - tests/test_domain_ca.py
  - tests/test_cli_ca.py
  - notes/injection-through-input.md
  - "0005"
  - "0009"
supersedes:
superseded_by:
---

# 0018 表示できない文字の入った URL は `Url` が断り、`Cli` はエラーメッセージの表示できない文字を書き換えて出す

## 背景

`Url` は scheme とホスト名しか確かめておらず、ESC や改行の入った URL も通していた（`notes/injection-through-input.md`）。

- `resolve` で `print` すると、端末が ESC から始まる並びを命令として読む
- 改行が入ると、`resolve` の出力が2行になる
- T11 で `Location` ヘッダーに入れると、改行のあとが別のヘッダーとして読まれる

## 決定

- domain の `Url.__post_init__` の最初で `self.value.isprintable()` を確かめ、`False` なら `InvalidUrlError` を投げる
- `isprintable()` が `False` になるもの（制御文字 `Cc` のほか、` ` の行区切り、`‮` の向きを変える文字、`​` の幅のない空白、`　` の全角空白など）を全部断る
- 半角空白と日本語は通す
- `Cli` は `_printable(text)` で、`isprintable()` が `False` の文字を `char.encode("unicode_escape").decode("ascii")`（`\x1b` など）に変える。4つのエラーメッセージは、どれも例外のメッセージをこれに通してから標準エラー出力に出す
- `resolve` が標準出力に出す URL は書き換えない

## 検討した他の案

| 案 | 採らなかった理由 |
| --- | --- |
| `Cli` が `resolve` の結果を出す前に検査する | T11 の HTTP の入口でも同じ検査を書くことになる。制御文字の入った URL は、どの入口から来ても正しい URL ではない |
| 制御文字（`Cc`）だけを断る | ` ` は改行として扱う部品がある。`‮` は表示の順番を入れ替え、別の URL に見せられる |
| 半角空白も断る | `isprintable()` が `True` で、端末やヘッダーで命令として読まれない。URL として正しいかは scheme とホスト名の検査に任せる |
| 不正な URL のメッセージに URL を入れない | 利用者がどの URL を断られたかわからなくなる。T6 で、メッセージに URL を入れると決めた（0005） |
| エラーメッセージを `repr(str(e))` で出す | 日本語も `パ` のような書き方になり、読めなくなる |
| `resolve` の出力も `_printable` に通す | スクリプトが受け取る URL が変わる。`shorten` からは表示できない文字が入らなくなった。ファイルを書き換えて入れたものは T16 で見つける |

## 結果

- `shorten $'https://example.com/a\e]0;hacked\ab'` は終了コード 1 になり、標準エラー出力には `https://example.com/a\x1b]0;hacked\x07b` と出る。ESC そのものは端末に届かない
- 検査だけを足した段階では、断った URL が `InvalidUrlError` のメッセージに入っているので、標準エラー出力から ESC が端末に届いていた。入口で断っても、断った理由を表示する経路が残る
- argparse は、知らないサブコマンドを `invalid choice: '\x1b[2J'` と `repr` で書くので、もともと ESC そのものは出ない
- 前から `urls.json` に入っている URL は、`Url` の検査を通らずに `resolve` で出る。T16 で、コードとの照合で見つける
