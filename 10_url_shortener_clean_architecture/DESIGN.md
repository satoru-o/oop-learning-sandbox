# 10 設計メモ（短縮URL・クリーンアーキテクチャ）

## 設計前提
- 層は domain / usecases / adapters / main の4つ。依存は**内側へだけ**向ける
- 差し替えたい部品（保存先・コード生成器）は、**使う側の usecases** が `Protocol` で約束ごとを書く
- adapters の具象クラスは `Protocol` を継承せず、メソッドの形を合わせるだけ
- 具象クラスを作って組み合わせるのは main の1か所だけ

## 1. 登場人物

| 名前 | 層 | ファイル | 役目 | 状態 |
| --- | --- | --- | --- | --- |
| `Url` | domain | `domain.py` | 正しい URL（http/https・ホスト名あり・表示できない文字なし）だけを表す値 | 済 |
| `InvalidUrlError` | domain | `domain.py` | 不正な URL を作ろうとしたときの例外 | 済 |
| `CodeNotFoundError` | domain | `domain.py` | 保存先にないコードで URL を取り出そうとしたときの例外 | 済 |
| `ShortenUrl` | usecases | `usecases.py` | URL を受け取って `Url` で検査し、コードを作って保存先に書き留め、コードを返す。すでに短縮してある URL なら、そのときのコードを返す | 済 |
| `UrlTamperedError` | domain | `domain.py` | 保存先の URL から計算し直したコードが、引いたコードと合わないときの例外（ファイルが書き換えられた） | 済 |
| `CodeCollisionError` | domain | `domain.py` | 作ったコードが、違う URL ですでに使われているときの例外。前の URL を上書きしない | 済 |
| `ResolveUrl` | usecases | `usecases.py` | コードを受け取り、保存先を見に行って元の URL を返す。コード生成器で URL からコードを計算し直し、合わなければ `UrlTamperedError` を投げる | 済 |
| `CodeGenerator` | usecases | `usecases.py` | コード生成器の約束ごと（Protocol）。`generate(url)` で URL からコードを作る | 済 |
| `UrlRepositoryError` | usecases | `usecases.py` | 保存先を読めないときの例外。`UrlRepository` を満たす保存先が投げ、`Cli` がメッセージと終了コード 1 に変える | 済 |
| `UrlRepository` | usecases | `usecases.py` | 保存先の約束ごと（Protocol）。「書き留める」（`save`）、「コードから URL を引く」（`find`）、「URL からコードを引く」（`find_code`）ができる | 済 |
| `InMemoryUrlRepository` | adapters | `adapters.py` | `dict` で「コード → URL」を覚える保存先。URL からコードを引くときは総当たりで探す。プログラムを終えると消える | 済 |
| `JsonFileUrlRepository` | adapters | `adapters.py` | JSON ファイルに `{"コード": "URL"}` を覚える保存先。プログラムを終えても残る。ファイルがなければ `__init__` で作る。ディレクトリもなければ、権限 `700` で作る。呼ばれるたびにファイルを読み、JSON として読めないか `{"コード": "URL"}` の形でなければ `UrlRepositoryError` を投げる。書くときは、`<パス>.lock` に `fcntl.flock` でロックを取ってから読み直し、権限 `600` の `.tmp` に書いてから名前を付け替える | 済 |
| `HashCodeGenerator` | adapters | `adapters.py` | 固定のソルトを鍵にして URL の HMAC（SHA-256）を取り、その結果を62進数で書き表して、英数字7文字のコードにする。同じ URL からはいつも同じコードができる | 済 |
| `Cli` | adapters | `cli.py` | `__init__` で `ShortenUrl` と `ResolveUrl` を受け取る。`run(argv)` で引数を `argparse` で読んでユースケースを呼び、結果を標準出力に、エラーを標準エラー出力に出して、終了コードを返す。エラーメッセージに入る表示できない文字は `\x1b` のような書き方に変える | 済 |
| `ShortenerHttpServer` / `ShortenerRequestHandler` | adapters | `web.py` | `http.server` の HTTP の入口。サーバーが `__init__` で `ShortenUrl` と `ResolveUrl` を受け取って持ち、ハンドラーが `self.server` から取り出して呼ぶ。`POST /shorten` でコードを、`GET /<コード>` で `302` と `Location` を返す。ユースケースの例外を HTTP のステータスに変える | 済 |
| main | main | `main.py` | 環境変数 `SHORTENER_SALT` からソルトを、`SHORTENER_DATA_FILE` から保存先のパスを読み、`create_usecases()` で具象クラスとユースケースを作る。`create_cli()` は `Cli` を、`create_server()` は `127.0.0.1:<SHORTENER_PORT>` で待ち受ける `ShortenerHttpServer` を組み立てる。`python -m shortener.main` は `Cli.run(sys.argv[1:])` の戻り値を `sys.exit` に渡す。どれかの環境変数が足りなければ、メッセージを標準エラー出力に出して終了コード 1 で止まる | 済 |
| serve | main | `serve.py` | `create_server()` で作ったサーバーを `serve_forever()` で動かす。`python -m shortener.serve` で起動する | 済 |

テストでは、`CodeGenerator` の代わりに `FixedCodeGenerator`（いつも同じコードを返す）や `SequenceCodeGenerator`（呼ばれるたびに、渡されたコードを順に返す）を使う。

## 2. 依存の向き

```
main ──作って渡す──▶ adapters
 │                  （adapters.py：InMemoryUrlRepository / JsonFileUrlRepository / HashCodeGenerator）
 │                  （cli.py：Cli）
 │                  （web.py：ShortenerHttpServer / ShortenerRequestHandler）
 │                     │ Cli と ShortenerRequestHandler はユースケースを呼ぶ
 ▼                     ▼
usecases（ShortenUrl / ResolveUrl / UrlRepository / CodeGenerator）
 │
 ▼
domain（Url / InvalidUrlError / CodeNotFoundError）
```

- 矢印は「import している」。どれも内側へ向いている
- domain と usecases は adapters を import しない
- 保存先とコード生成器は、usecases の `Protocol` を import しなくても約束を満たせる
- `Cli` と `web.py` は usecases と domain を import する。main だけが `Cli` と `ShortenerHttpServer` を import する。`serve.py` は main の `create_server()` を呼ぶだけ

## 3. 処理の流れ

### shorten
1. `Cli.run` が引数から URL の文字列を受け取り、`ShortenUrl` に渡す
2. `ShortenUrl` が `Url` を作って検査する（不正なら `InvalidUrlError`）
3. 保存先に URL からコードを引く。見つかれば、そのコードを返す（5へ）
4. 見つからなければ、コード生成器に URL を渡してコードを作る。そのコードで違う URL が引けたら `CodeCollisionError` を投げる。引けなければ、保存先に「コード → URL」を書き留める
5. コードを返し、`Cli.run` が標準出力に表示して 0 を返す。`InvalidUrlError` なら、`Cli.run` がメッセージを標準エラー出力に出して 1 を返す

### resolve
1. `Cli.run` が引数からコードを受け取り、`ResolveUrl` に渡す
2. `ResolveUrl` が保存先を見に行く
3. 見つかれば、コード生成器で URL からコードを計算し直す。引いたコードと合わなければ `UrlTamperedError` を投げ、`Cli.run` がメッセージを標準エラー出力に出して 1 を返す
4. 合えば URL を返し、`Cli.run` が標準出力に表示して 0 を返す。なければ `CodeNotFoundError` を投げ、`Cli.run` がメッセージを標準エラー出力に出して 1 を返す

## 4. まだ決めていないこと

- コードの型: `str` のままか、`ShortCode` という値オブジェクトにするか

`-` で始まるコードは、T9c でコードを英数字だけにしたので出てこない（ADR 0011）。

ユースケースの戻り値（README の問4）は、T4 で `str` に決めた。`ShortenUrl.execute` も `ResolveUrl.execute` も `str` を返す
