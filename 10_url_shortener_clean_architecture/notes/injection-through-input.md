---
title: 入力が後ろの部品で命令として読まれる穴
date: 2026-12-04
topic: security
summary: "コマンドインジェクションは、受け取った文字列をシェルのコマンドにつなげて実行したときに起きる。10章のプログラムは文字列を実行しないので起きない。ただ、Url が制御文字を通すので、resolve の出力で端末が ESC を命令として読む穴（端末エスケープシーケンスインジェクション）と、改行で出力が2行になる穴がある。T11 では Location ヘッダーを切られる穴になる。T13 で扱う"
related:
  - src/shortener/domain.py
  - src/shortener/cli.py
  - notes/special-characters-in-url-and-shell.md
  - TICKETS.md
---

# 入力が後ろの部品で命令として読まれる穴

T9c の打ち合わせで、「コマンドしだいで任意のコードが実行されることはあるか」を調べた。
ここに出てくる穴は、どれも同じ形をしている。
利用者が入れた文字列が、後ろの部品（シェル、端末、HTTP のヘッダー）に届き、そこで値ではなく命令や区切りとして読まれる。

## 1. コマンドインジェクション

プログラムが、受け取った文字列をつなげてシェルのコマンドを作り、実行するときに起きる。

```python
os.system(f"echo {code}")
```

`code` に `abc; rm -rf ~` が入っていると、シェルは `;` でコマンドを2つに分け、`rm -rf ~` も実行する。
`subprocess.run(..., shell=True)` でも同じことが起きる。

外のコマンドを呼ぶときは、引数をリストで渡す。

```python
subprocess.run(["echo", code])
```

リストで渡すと、シェルを通らずにコマンドが起動する。
`;` や `$(...)` は特別な意味を持たず、`code` はそのまま1つの引数として届く。

## 2. 10章のプログラムでは起きない

`Cli` は、受け取った文字列を `ShortenUrl.execute` か `ResolveUrl.execute` に渡すだけである。
文字列は `dict` に入るか、`dict` から引かれる。
`eval` も `os.system` も `subprocess` も使っていない。

引用符で囲んだ `$(...)` を渡して確かめた。

```
$ SHORTENER_SALT=dev-salt ... shortener.main resolve '$(touch /tmp/claude-1000/x)'
コードが見つかりません: $(touch /tmp/claude-1000/x)
$ ls /tmp/claude-1000/x
ls: cannot access '/tmp/claude-1000/x': No such file or directory
```

文字列はただの値として `ResolveUrl` に届き、ファイルは作られなかった。

## 3. 利用者のシェルの中では起きる

引用符なしで次のように打つと、bash は `resolve` を起動する前に `$(...)` の中身を実行する。

```
$ ... shortener.main resolve $(touch x)
```

`resolve abc;rm x` と打つと、bash は `;` でコマンドを分け、`resolve abc` のあとに `rm x` を実行する。
どちらも、私たちのプログラムが起動する前にシェルがやることなので、プログラムの側では止められない。

プログラムの側でできるのは、配る文字列を安全な文字だけにすることである。
`HashCodeGenerator` のコードは英数字だけでできている（0011）。
利用者がコードを引用符なしでシェルに貼り付けても、シェルが何かを実行することはない。

## 4. 端末エスケープシーケンスインジェクション

domain の `Url` は、scheme が http か https か、ホスト名があるかだけを確かめている。
制御文字の入った URL も通る。

```python
>>> Url("https://example.com/a\x1b]0;hacked\x07b")
Url(value='https://example.com/a\x1b]0;hacked\x07b')
>>> Url("https://example.com/a\nb")
Url(value='https://example.com/a\nb')
```

`\x1b` は ESC という制御文字である。
端末は、ESC で始まる並びを文字として表示せず、端末への命令として読む。
この URL を `shorten` で保存して `resolve` すると、`Cli` が URL をそのまま `print` する。
端末は `\x1b]0;hacked\x07` を「ウィンドウのタイトルを `hacked` にする」という命令として読む。
端末によっては、色を変える、画面を消すといった命令も通る。

## 5. 改行で出力の行が増える

改行の入った URL を `resolve` すると、出力が2行になる。

```
https://example.com/a
b
```

`url=$(... resolve abc1234)` のように出力を変数に受けたスクリプトは、改行を含んだ値を受け取る。
出力を1行ずつ読むスクリプトなら、1つの URL を2つに読み違える。

## 6. HTTP のヘッダーインジェクション（T11）

T11 で HTTP の入口を作り、`resolve` の結果を `Location` ヘッダーに入れてリダイレクトするとする。
HTTP のヘッダーは、1行に1つ書く。
URL に改行（`\r\n`）が入っていると、`Location` の行が途中で切れ、改行のあとの文字列が別のヘッダーとして読まれる。
送る側が、偽のヘッダーを足せてしまう。

## 7. T13 に積んだ

4〜6の穴は、TICKETS.md の T13（発展）「制御文字（ESC・改行など）の入った URL は受け付けない」として積んだ。
検査を domain の `Url` に置くか、`Cli` が表示する前に置くか、といった層の話は、T13 の打ち合わせで決める。

## 8. T13 でふさいだ

- domain の `Url.__post_init__` が、`self.value.isprintable()` が `False` なら `InvalidUrlError` を投げる。ESC・改行・DEL のほか、`\u2028`（行区切り）や `\u202e`（文字の向きを変える）も断る
- `Cli` は、エラーメッセージに入る表示できない文字を `\x1b` のような書き方に変えて出す。断った URL は `InvalidUrlError` のメッセージにそのまま入っているので、検査だけでは標準エラー出力から ESC が端末に届いていた
- 決めた理由は ADR 0018 にある
