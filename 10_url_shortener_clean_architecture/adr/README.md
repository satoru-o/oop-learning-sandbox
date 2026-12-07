# ADR（設計判断の記録）

10章で決めた設計判断を、1件1ファイルで書き溜めます。

## 書き方

- ファイル名は `NNNN-短い名前.md`（番号は通し。欠番にしない）
- 先頭に YAML のヘッダーを付ける。AI や grep がヘッダーだけで中身の要点を拾えるようにするため
- 本文は「背景 → 決定 → 検討した他の案 → 結果」の順
- 決定を覆すときは、元のファイルを消さずに `status: superseded` にし、`superseded_by` に新しい番号を書く

### ヘッダーの項目

| 項目 | 内容 |
| --- | --- |
| `id` | 通し番号（ファイル名と同じ4桁） |
| `title` | 何を決めたか（1行） |
| `status` | `proposed`（検討中） / `accepted`（採用） / `superseded`（置き換え済み） |
| `date` | 決めた日（YYYY-MM-DD） |
| `layer` | どの層の判断か（`domain` / `usecases` / `adapters` / `main` / `test` / `all`） |
| `decision` | 決定の要約（1行）。本文を読まずに判断できるように書く |
| `related` | 関係するファイルや ADR の番号 |
| `supersedes` / `superseded_by` | 置き換えの関係（なければ空） |

## 一覧

| id | title | status |
| --- | --- | --- |
| [0001](0001-value-object-field-name.md) | 値オブジェクトの中身は `value` で取り出す | accepted |
| [0002](0002-value-object-as-frozen-dataclass.md) | 値オブジェクトは frozen dataclass で作る | accepted |
| [0003](0003-protocol-in-usecases.md) | 保存先とコード生成器の Protocol は、使う側の usecases に置く | accepted |
| [0004](0004-code-not-found-as-exception.md) | 保存先にないコードは `CodeNotFoundError` にし、`None` を例外に変えるのは `ResolveUrl` | accepted |
| [0005](0005-shorten-url-validates-with-url.md) | `ShortenUrl` は URL を `str` で受け取り、中で `Url` を作って検査する | accepted |
| [0006](0006-same-url-by-exact-match-and-find-code.md) | 「同じ URL」は文字列の完全一致とし、保存先に URL からコードを引く `find_code` を足す | accepted |
| [0007](0007-code-from-hmac-with-fixed-salt.md) | コードは固定ソルトを鍵にした URL の HMAC から作り、URL 用 base64 の先頭7文字にする | superseded（0011） |
| [0008](0008-cli-receives-usecases-and-returns-exit-code.md) | `Cli` は `__init__` でユースケースを受け取り、`run(argv)` で終了コードを返す | accepted |
| [0009](0009-cli-output-streams-exit-codes-and-argparse.md) | 結果は標準出力・エラーは標準エラー出力に出して終了コード 1 を返し、引数は `argparse` のサブコマンドで読む | accepted |
| [0010](0010-main-reads-salt-from-env-and-stops-without-it.md) | main はソルトを環境変数 `SHORTENER_SALT` から読み、設定されていないか空なら止まる | accepted |
| [0011](0011-code-as-base62-of-hmac.md) | コードは固定ソルトを鍵にした URL の HMAC を62進数で書き表し、英数字7文字にする | accepted |
| [0012](0012-json-file-repository-path-from-env-and-read-each-call.md) | `JsonFileUrlRepository` は `SHORTENER_DATA_FILE` のパスに `{"コード": "URL"}` を書き、呼ばれるたびにファイルを読む | accepted |
| [0013](0013-atomic-write-with-tmp-file-and-os-replace.md) | JSON ファイルは同じディレクトリの `.tmp` に書き終えてから、`os.replace` で本物の名前に付け替える | accepted |
| [0014](0014-env-file-with-uv-run-and-gitignore.md) | 環境変数は `.env` に書いて `uv run --env-file` で渡し、`.env` は `.gitignore` に入れて権限 `600` にする | accepted |
| [0015](0015-json-file-repository-creates-directory-with-700.md) | `JsonFileUrlRepository` は、`SHORTENER_DATA_FILE` のディレクトリがなければ権限 `700` で作る | accepted |
| [0016](0016-url-repository-error-in-usecases.md) | 保存先を読めないことは usecases の `UrlRepositoryError` で表し、`Cli` が終了コード 1 に変える | accepted |
| [0017](0017-json-file-written-with-600.md) | JSON ファイルは、権限 `600` で作った `.tmp` に書いてから付け替える | accepted |
| [0018](0018-url-rejects-unprintable-and-cli-escapes-messages.md) | 表示できない文字の入った URL は `Url` が断り、`Cli` はエラーメッセージの表示できない文字を書き換えて出す | accepted |
| [0019](0019-resolve-url-recomputes-code-to-detect-tampering.md) | `ResolveUrl` は URL からコードを計算し直し、合わなければ `UrlTamperedError` を投げる | accepted |
| [0020](0020-code-collision-raises-instead-of-overwriting.md) | 作ったコードが違う URL ですでに使われていたら、上書きせずに `CodeCollisionError` を投げる | accepted |
| [0021](0021-file-lock-around-save.md) | `save` の読む → 足す → 書くは、`<パス>.lock` に `fcntl.flock` でロックを取って行う | accepted |
| [0022](0022-http-entry-with-http-server.md) | HTTP の入口は `http.server` で作り、ユースケースはサーバーに持たせ、`127.0.0.1` だけで待ち受ける | accepted |
