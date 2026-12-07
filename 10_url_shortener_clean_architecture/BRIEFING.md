# 10 打ち合わせ（短縮URL・クリーンアーキテクチャ）

<!-- 10章は途中（T3 まで済）からこのひな形を使い始めた。1〜3節は、その時点のコードを見て書き、T9a のあとで今のコードに合わせて直した。 -->

## 1. 何を作るか

- 一言で：長い URL を渡すと短いコードを返し、そのコードを渡すと元の URL を返す CLI
- 入力と出力の具体例：
  - `shorten https://example.com/very/long/path` → `abc123`
  - `resolve abc123` → `https://example.com/very/long/path`
  - `shorten ftp://example.com` → エラー
- やらないこと：URL の有効期限、アクセス数の集計、利用者ごとの管理

## 2. Story Map（簡易版）

| | shorten | resolve |
| --- | --- | --- |
| 入口 | `Cli.run` の `shorten <URL>`（T9a） | `Cli.run` の `resolve <コード>`（T9a） |
| ユースケース | `ShortenUrl.execute(url)`（T2・T7） | `ResolveUrl.execute(code)`（T4・T5） |
| domain | `Url` で URL を検査（T6） | （なし） |
| 部品 | `UrlRepository.find_code(url)`（T7）、`CodeGenerator.generate(url)`（T8）、`UrlRepository.save(code, url)`（T1） | `UrlRepository.find(code)`（T1） |
| 出力 | コードを表示（T9a） | URL を表示。なければエラー表示（T5・T9a） |

## 3. Walking Skeleton

10章ではやっていない。内側の部品から作り始めたので、入口から出力までは T9a の `Cli` で初めてつながった。

- 通す操作：shorten と resolve
- 流れ：`Cli.run` → `ShortenUrl` / `ResolveUrl` → `InMemoryUrlRepository` → `Cli.run` が表示
- 確かめるテスト：`tests/test_cli_ca.py`（T9a）。`make_cli()` が main の代わりに組み立てる

## 4. チケットごとのメモ

### T4：`ResolveUrl` にコードを渡すと、元の URL を返す（要求2）

- 使う側：本番では、T9 で作る CLI の `resolve` が `ResolveUrl.execute(code)` を呼ぶ。CLI はまだないので、T4 ではテストが CLI の代わりに `ResolveUrl.execute` を呼ぶ
- `ResolveUrl` が使う部品：`UrlRepository.find(code)`。T1 で `InMemoryUrlRepository.find` として作ってある
- 触るファイル：
  - `tests/test_usecases_ca.py`：Claude が Red のテストを足す
  - `src/shortener/usecases.py`：Green で `ResolveUrl` を足す
  - 前からあるテストの呼び出しは変わらない（`ResolveUrl` は新しく作るクラスなので）
- Test List：
  - [x] 保存先に `"abc123"` → `"https://example.com/very/long/path"` を `save` しておくと、`ResolveUrl.execute("abc123")` がその URL を返す
  - [x] `ShortenUrl` と `ResolveUrl` に同じ保存先を渡す。`ShortenUrl.execute` で短縮して返ってきたコードを `ResolveUrl.execute` に渡すと、元の URL が返る
- まだ決めていないこと：
  - `ResolveUrl` を作るときの引数の書き方：`ShortenUrl` と同じく、キーワード引数 `repository=` で保存先を渡す形にする（Red のテストでこの形に決める）
  - 決めた：`ResolveUrl.execute` の戻り値は `str`。`ShortenUrl.execute(url: str) -> str` と揃え、保存先も `str` のまま扱う
  - 保存先にないコードを渡されたときにどうするか：T5 で決める。T4 のテストでは扱わない

### T5：存在しないコードを `ResolveUrl` に渡すとエラーになる

- 使う側：本番では、T9 で作る CLI の `resolve` が `ResolveUrl.execute(code)` を呼び、見つからなかったことをメッセージと終了コードに変える。CLI はまだないので、T5 ではテストが CLI の代わりに `ResolveUrl.execute` を呼ぶ
- `ResolveUrl` が使う部品：`UrlRepository.find(code)`。見つからないとき、`InMemoryUrlRepository.find` は `None` を返す（`dict.get` の戻り値）
- 触るファイル：
  - `tests/test_usecases_ca.py`：Claude が Red のテストを足す
  - `src/shortener/usecases.py`：Green で `ResolveUrl.execute` を直す
  - `src/shortener/domain.py`：Green で見つからないことを表す例外クラスを足す
- Test List：
  - [x] 何も `save` していない保存先を渡した `ResolveUrl` に `"nothing"` を渡すと、`CodeNotFoundError` が投げられ、メッセージに `"nothing"` が入る
- 決めたこと：
  - 見つからないときは例外を投げる。`None` は返さない
  - 例外クラスは domain の `domain.py` に、`InvalidUrlError` と並べて置く
  - `UrlRepository.find` は `str | None` のまま。`None` を例外に変えるのは `ResolveUrl`。保存先ごとに同じ処理を書かなくてよい
  - 例外クラスの名前は `CodeNotFoundError`（`InvalidUrlError` と同じく「何がどうだったか + Error」）
  - `InvalidUrlError` と同じく、例外のメッセージに渡されたコードを入れる。T9 の CLI がエラー表示に使える
- Refactor で直したこと：
  - `ResolveUrl.execute` の戻り値の型注釈を `str | None` から `str` にした。見つからないときは例外を投げ、`None` を返さなくなったため
  - 見つからないことの確かめ方を `if not url:` から `if url is None:` にした。`find` が「見つからない」を表すのに使う `None` だけを確かめる

### T6：`ShortenUrl` に不正な URL を渡すとエラーになる（要求4）

- 使う側：本番では、T9 で作る CLI の `shorten` が `ShortenUrl.execute(url)` を呼び、不正な URL だったことをメッセージと終了コードに変える。CLI はまだないので、T6 ではテストが CLI の代わりに `ShortenUrl.execute` を呼ぶ
- `ShortenUrl` が使う部品：domain の `Url`。`Url(value)` は、http/https でないときやホスト名がないときに `InvalidUrlError` を投げる（作り終えて、`test_domain_ca.py` でテスト済み）
- 検査する場所：`DESIGN.md` の「3. 処理の流れ」の shorten の2番に、「`ShortenUrl` が `Url` を作って検査する」と書いてある。T6 はこのとおりに作る
- 触るファイル：
  - `tests/test_usecases_ca.py`：Claude が Red のテストを足す
  - `src/shortener/usecases.py`：Green で `ShortenUrl.execute` を直す
  - 前からある `ShortenUrl` のテストは、どれも `https://example.com/very/long/path` を渡しているので、`Url` の検査を通る
- Test List：
  - [x] `ShortenUrl.execute("ftp://example.com")` を呼ぶと `InvalidUrlError` が投げられ、メッセージに `"ftp://example.com"` が入る
  - [x] `ShortenUrl` と `ResolveUrl` に同じ保存先を渡す。`ShortenUrl.execute("ftp://example.com")` が `InvalidUrlError` を投げたあと、生成器が返すはずだった `"abc123"` を `ResolveUrl.execute` に渡すと `CodeNotFoundError` が投げられる（不正な URL は保存先に書き留めない）
- 決めたこと：
  - `ShortenUrl.execute` の引数は `str` のまま。`ShortenUrl` が中で `Url` を作って検査する。CLI は domain の `Url` を知らなくてよい
  - 保存先に書き留める値は `str` のまま。`UrlRepository.save(code, url: str)` の約束は変えない。`ResolveUrl` の戻り値 `str` ともそろう
  - `ShortenUrl` は `InvalidUrlError` を受け止めず、そのまま外へ通す。T5 の `CodeNotFoundError` と同じく、CLI は domain の例外を `except` する
  - 2件目は `repository.find` を直接見ずに、`ResolveUrl` で引いて確かめる。利用者の操作の順（shorten に失敗してから resolve）に沿わせ、T4 の2件目と同じく2つのユースケースをつなぐ形にする
- まだ決めていないこと：なし
- Refactor で直したこと：
  - `Url(url)` の戻り値を `valid_url` で受け、`save(code, valid_url.value)` に渡すようにした。検査を通った値を保存していると読める
  - その行に「不正な URL なら `InvalidUrlError` を投げる」とコメントを足した。作ったオブジェクトを捨てずに使うようになっても、この行が検査を兼ねていることは `Url` の中身を見ないとわからないため

### T7：同じ URL を2回短縮すると、同じコードを返す（要求3）

- 使う側：本番では、T9 で作る CLI の `shorten` が `ShortenUrl.execute(url)` を呼ぶ。同じ URL で2回 `shorten` されても、CLI は返ってきたコードを表示するだけ。CLI はまだないので、T7 ではテストが CLI の代わりに `ShortenUrl.execute` を2回呼ぶ
- `ShortenUrl` が今使っている部品：
  - `CodeGenerator.generate()`：新しいコードを作る
  - `UrlRepository.save(code, url)`：「コード → URL」を書き留める
  - `UrlRepository.find(code)`：コードから URL を引く。`ShortenUrl` はまだ使っていない
- テスト用の生成器：前からある `FixedCodeGenerator` は、何回呼んでもいつも同じコードを返す。これで2回短縮すると、今のコードのままでも同じコードが返り、テストが最初から通ってしまう。そこで、呼ばれるたびに違うコードを順に返す `SequenceCodeGenerator` をテストファイルに足す
- 触るファイル：
  - `tests/test_usecases_ca.py`：Claude が `SequenceCodeGenerator` と Red のテストを足す
  - `src/shortener/usecases.py`：Green で `ShortenUrl.execute` を直す
  - ほかに触るファイルがあるかは、下の「まだ決めていないこと」しだい
  - 前からあるテストの呼び出しは変わらない（`ShortenUrl` の `__init__` の引数は変えないので）
- Test List：
  - [x] 生成器が1回目に `"abc123"`、2回目に `"xyz789"` を返すようにしておく。`https://example.com/very/long/path` を2回 `ShortenUrl.execute` すると、2回とも `"abc123"` が返る
  - [x] 同じ生成器で、違う URL を1回ずつ短縮すると、1回目は `"abc123"`、2回目は `"xyz789"` が返る（今のコードでも通る。Green で「いつも1回目のコードを返す」ような作りになっていないかを確かめる柵）
- 決めたこと：
  - `UrlRepository` に `find_code(url) -> str | None` を足す。`find(code)` と同じく、見つからないときは `None` を返す
  - `ShortenUrl.execute` は、新しいコードを作る前に `find_code` で聞く。見つかればそのコードを返し、生成器は呼ばず、保存もしない
  - `InMemoryUrlRepository.find_code` は `_table.items()` を総当たりで探す。保存される URL は少ないので、逆向きの `dict` は持たない。遅くなったら直すのは `InMemoryUrlRepository` の中だけで、`ShortenUrl` は変わらない
  - 「同じ URL」は、文字列がまったく同じときだけ。`https://example.com` と `https://example.com/` のような表記ゆれは別の URL として扱い、別のコードを返す。どちらのコードで引いても同じページが開くので、利用者は困らない。表記ゆれをそろえたくなったら、あとで URL を整える処理を足す
- まだ決めていないこと：なし
- Refactor で直したこと：
  - `ShortenUrl.execute` の `if code:` を `if code is not None:` にした。T5 の `ResolveUrl.execute` と同じく、`find_code` が「見つからない」を表すのに使う `None` だけを確かめる
  - メソッド名を `url_to_code` から `find_code` にした。`find(code)` と並べたとき、どちらも保存先から引く操作だと読める
  - `InMemoryUrlRepository.find_code` のループ変数を `_code` / `_url` から `saved_code` / `saved_url` にした。先頭の `_` は「使わない変数」の印としてよく使われるため。引数の `url` と、保存先にあった `saved_url` を読み分けられる

### T8：本物のコード生成器 `HashCodeGenerator`（固定ソルトの HMAC）を作る

- 使う側：`ShortenUrl.execute` が `self._generator.generate(...)` を呼ぶ（T2 から呼んでいる）。今は、テストが `FixedCodeGenerator` と `SequenceCodeGenerator` を渡している。本番では、T9 で作る main が `HashCodeGenerator` を作り、`ShortenUrl` の引数 `generator` に渡す
- 約束の変更：usecases の `CodeGenerator`（Protocol）を `generate()` から `generate(url: str) -> str` に変える。ハッシュを取るには URL が要るため
- 触るファイル：
  - `tests/test_usecases_ca.py`：Claude が `FixedCodeGenerator` と `SequenceCodeGenerator` の `generate` に引数 `url` を足す。`HashCodeGenerator` を `ShortenUrl` に渡すテストを足す
  - `tests/test_adapters_ca.py`：Claude が `HashCodeGenerator` の Red のテストを足す
  - `src/shortener/usecases.py`：Green で `CodeGenerator` の約束を変え、`ShortenUrl.execute` から URL を渡す
  - `src/shortener/adapters.py`：Green で `HashCodeGenerator` を足す
- Test List：
  - [x] `generate` が返すコードは7文字
  - [x] `generate` が返すコードは、英大文字・英小文字・数字・`-`・`_` だけでできている（100個の URL で確かめる）
  - [x] 同じソルトで同じ URL を渡すと、同じコードが返る
  - [x] 同じソルトで違う URL を渡すと、違うコードが返る
  - [x] 同じ URL でも、ソルトが違うと違うコードが返る
  - [x] `ShortenUrl` に `HashCodeGenerator` と `InMemoryUrlRepository` を渡す。短縮して返ってきたコードは、同じ生成器で `generate(url)` したコードと同じ。そのコードを `ResolveUrl.execute` に渡すと、元の URL が返る
- 決めたこと：
  - コードは URL のハッシュから作る。乱数は使わない。同じ URL からは、いつも同じコードができる
  - ハッシュには、アプリ全体で1つの固定のソルトを混ぜる。混ぜ方は標準ライブラリの `hmac`。ソルトを知らない人は、URL からコードを計算できない
  - 呼ぶたびに新しいソルトを作る方法はとらない。同じ URL でも毎回違うコードになり、ハッシュにした意味がなくなるため
  - クラス名は `HashCodeGenerator`。ソルトは `__init__` のキーワード引数 `salt`（`str`）で受け取る。本番では T9 の main が渡す
  - 使う文字は英大文字・英小文字・数字・`-`・`_` の64種類。`!#$%&?` は、URL の中（`#` はフラグメント、`?` はクエリの始まりなど）でもシェルの中（`&` は背景実行、`$` は変数展開など）でも別の意味を持つので使わない
  - コードは7文字（64種類で約4.4兆通り）
  - 7文字に切り詰めたコードが、違う URL どうしでぶつかることは、この章の件数ならまず起きないとみなす。ぶつかったときの手当ては T12（発展・やらなくてもよい）に回す
- まだ決めていないこと：なし
- Refactor で直したこと：
  - `HashCodeGenerator.__init__` の引数 `salt` に型注釈 `str` を付けた。`generate(self, url: str)` とそろえる
  - `.digest()[:8]` の `[:8]` を外し、HMAC の結果32バイトを丸ごと base64 にするようにした。base64 は先頭から順に変換するので、先頭7文字は変わらない。バイト数と文字数の2回の切り出しが、文字数の1回だけになる
  - HMAC のオブジェクトを受ける変数の名前を `hashed_url` から `hmac_url` にした。`hmac.new` が返すのはハッシュの結果ではなく、`.digest()` で結果を取り出す HMAC のオブジェクトのため
  - コードの長さ7に `CODE_LENGTH` という名前を付け、`adapters.py` の定数にした
  - `import base64` と `import hmac` をアルファベット順に並べた

### T9（T9a・T9b・T9c に分けた）

最初は「CLI で `shorten` / `resolve` が動き、組み立てを main の1か所に置く」を1枚のチケットにしていた。
`Cli` はテストで確かめる部品で、main はテストを書かずシェルで確かめる組み立て役なので、確かめ方も触るファイルも違う。
そこで、`Cli` を T9a、main を T9b に分けた。
点検の途中で、`-` で始まるコードを `resolve` できないことがわかったので、T9c として足した。

### T9a：`Cli` の `run` で `shorten` / `resolve` が動く

- 使う側：本番では、T9b で作る main が `Cli.run(sys.argv[1:])` を呼ぶ。main はまだないので、T9a ではテストが main の代わりに `Cli` を組み立てて `run` を呼ぶ
- `Cli` が使う部品（どれも作り終えてテスト済み）：
  - `ShortenUrl.execute(url)`：コードを返す。不正な URL なら `InvalidUrlError` を投げる
  - `ResolveUrl.execute(code)`：URL を返す。保存先にないコードなら `CodeNotFoundError` を投げる
- 気をつけること：`InMemoryUrlRepository` は、プログラムを終えると中身が消える。シェルで `shorten` と `resolve` を別々に打つと、それぞれ別のプログラムとして動く。そのため、`shorten` で書き留めた URL は、次に打った `resolve` からは見えない
- 触るファイル：
  - `tests/test_cli_ca.py`（新しく作る）：Claude が Red のテストを足す
  - `src/shortener/cli.py`（新しく作る）：Green で `Cli` を書く
- Test List：
  - [x] `run(["shorten", "https://example.com/very/long/path"])` で、コードが標準出力に出て、0 が返る
  - [x] `run(["shorten", "ftp://example.com"])` で、`ftp://example.com` を含むメッセージが標準エラー出力に出て、1 が返る。標準出力には何も出ない
  - [x] `run(["shorten", ...])` で出たコードを `run(["resolve", コード])` に渡すと、元の URL が標準出力に出て、0 が返る
  - [x] `run(["resolve", "nothing"])` で、`nothing` を含むメッセージが標準エラー出力に出て、1 が返る。標準出力には何も出ない
- 決めたこと：
  - 保存先は `InMemoryUrlRepository` のまま進める。テストでは、1つの `InMemoryUrlRepository` を `shorten` と `resolve` の両方に渡して確かめる。シェルで `shorten` から `resolve` まで通るのは、T10 で JSON ファイル版に替えてから
  - テストは `Cli` を Python から直接呼び、出力を pytest の `capsys` で受け取る。`subprocess` で起動すると、`shorten` と `resolve` が別のプログラムになり、保存先の中身が消えるため
  - `Cli` は `__init__` のキーワード引数 `shorten_url` と `resolve_url` で、`ShortenUrl` と `ResolveUrl` を受け取る。保存先とコード生成器は受け取らない。`Cli` が `ShortenUrl` を作ると、組み立てる場所が main と `Cli` の2か所に分かれるため。テストでは、テストの `make_cli()` が main の代わりにユースケースを作って渡す
  - `Cli` は `src/shortener/cli.py` に新しく作る。層は adapters。`adapters.py` の部品はユースケースから呼ばれる側で、`Cli` はユースケースを呼ぶ側なので、ファイルを分ける
  - `Cli` は `run(引数のリスト)` で呼び、終了コード（`int`）を返す。`run` の中では `sys.argv` を読まず、`sys.exit` も呼ばない。main が `sys.exit(cli.run(sys.argv[1:]))` と書く
  - コマンドライン引数は `argparse` のサブコマンド（`add_subparsers`）で読む。引数の間違いには `argparse` が自分で `sys.exit(2)` を呼ぶ。「`run` は `sys.exit` を呼ばない」の例外になるが、引数の間違いのテストは書かないので、このままにする
  - うまくいったら、結果を標準出力に出して 0 を返す。`InvalidUrlError` と `CodeNotFoundError` は、メッセージを標準エラー出力に出して 1 を返す。シェルで結果を変数に受けたとき、エラーメッセージが混ざらないようにするため
- まだ決めていないこと：なし
- Refactor で直したこと：
  - `argv[0]` と `argv[1]` を直接読むのをやめ、`argparse` で読むようにした。知らないコマンドを渡すと `run` が `None` を返し、URL を付け忘れると `IndexError` が出ていたため。`argparse` は、どちらも使い方のメッセージを出して終了コード 2 で止める
  - パーサーを作る処理は `_build_parser` に分け、`__init__` で1回だけ作って `self._parser` に入れた。パーサーも `Cli` の責任に入る（コマンドの形が変わるときに、パーサーと `run` をいっしょに直す）。メソッドを分けたのは、`run` を「引数を読む → ユースケースを呼ぶ → 表示する」だけにして読みやすくするため
  - `parse_args` には `run` の引数 `argv` を渡す。一度 `sys.argv[1:]` を渡してしまい、pytest を起動したときの引数（`10_url_shortener_clean_architecture` など）がコマンドとして読まれて、4件とも `SystemExit: 2` で落ちた
  - `_build_parser` の戻り値の型注釈を `str` から `argparse.ArgumentParser` にした
  - `try` の中を `execute` の行だけにし、`print` と `return 0` を `try` / `except` のあとに出した。どの行が例外を投げるのかが読んでわかる
  - エラーメッセージに「不正な URL です: 」「コードが見つかりません: 」を付けた。URL やコードだけでは、利用者に何がいけなかったのかわからないため
  - `run` の引数の型注釈を `list` から `list[str]` にした

### T9b：main の1か所で組み立て、シェルから起動できる

- 使う側：利用者がシェルで `python -m shortener.main shorten <URL>` と打つ
- main が作る部品：`HashCodeGenerator(salt=...)`、`InMemoryUrlRepository()`、`ShortenUrl`、`ResolveUrl`、`Cli`
- 触るファイル：
  - `src/shortener/main.py`（新しく作る）：組み立てを書く
  - `README.md`：「実行方法」に起動のしかたを書く
- 確かめ方：main はテストを書かず、シェルで `shorten` と `resolve` を打って確かめる（`resolve` は T10 まで `CodeNotFoundError` のメッセージになる）
- 決めたこと（T9 の打ち合わせで決めた）：
  - ソルトは環境変数 `SHORTENER_SALT` から main が読む。`main.py` に定数で書くと、ソースを読んだ人にソルトがわかってしまうため。設定されていなければ、main がメッセージを標準エラー出力に出して終了コード 1 で止まる
  - 起動はリポジトリの一番上で `SHORTENER_SALT=... PYTHONPATH=10_url_shortener_clean_architecture/src uv run python -m shortener.main shorten <URL>`。`main.py` の末尾に `if __name__ == "__main__":` を書く
- 決めたこと（作りながら決めた）：
  - 組み立ては `create_cli()` に書く。テストの `make_cli()` と同じく、保存先を1つ作って `ShortenUrl` と `ResolveUrl` の両方に渡す
  - ソルトが空の文字列（`SHORTENER_SALT=`）のときも、設定されていないときと同じく止める（`if not SHORTENER_SALT:`）。空の鍵では、ソースを読まなくても誰でも同じコードを作れてしまい、ソルトを環境変数に出した意味がなくなるため
  - ソルトがないとき、`create_cli()` は `ValueError` を投げ、`if __name__ == "__main__":` の中で受け止めて、メッセージを標準エラー出力に出し `sys.exit(1)` で止める。`Cli.run` が `InvalidUrlError` を受け止めるのと同じ形にした
  - `sys.exit(cli.run(sys.argv[1:]))` で、`run` が返した終了コードをシェルに渡す
- 確かめた結果（Claude のシェルで `python3 -m shortener.main` を打った）：
  - `shorten https://example.com/very/long/path` → `re71xwq`、終了コード 0。同じ URL をもう一度打っても `re71xwq`。ソルトを `other` に変えると `R8LOZ2_`
  - `shorten ftp://example.com` → `不正な URL です: ftp://example.com`、終了コード 1。標準出力は空
  - `resolve abc1234` → `コードが見つかりません: abc1234`、終了コード 1
  - `SHORTENER_SALT` なし・空 → `環境変数 SHORTENER_SALT が存在しません`、終了コード 1
- まだ決めていないこと：なし
- 作りながら直したこと：
  - 環境変数の名前を `"API_KEY"` と書いていたので、`os.getenv` が `None` を返し、`HashCodeGenerator` の中の `None.encode()` で `AttributeError` になった。`"SHORTENER_SALT"` に直した
  - `cli.run(sys.argv)` と書いていたのを `sys.argv[1:]` にした。先頭のファイルのパスを `argparse` がコマンドとして読んでしまうため
  - `run` の戻り値を捨てていたので、不正な URL でも終了コードが 0 になった。`sys.exit(...)` に渡すようにした
  - エラーメッセージを `f"環境変数 {SHORTENER_SALT} が存在しません"` と書いていたので、変数の値の `None` が入った。波かっこを外して名前を文字で書いた
  - `try` / `except` を足したときに `run` を呼ぶ行が消え、1〜3 が何も出さずに終了コード 0 で終わった。`try` / `except` の後ろに戻した
- Refactor で直したこと：
  - `HashCodeGenerator(SHORTENER_SALT)` を `HashCodeGenerator(salt=SHORTENER_SALT)` にした。ADR 0007 でキーワード引数 `salt` で受け取ると決めたため
  - import を ruff の並び順（モジュール名と名前のアルファベット順）にそろえた

### T9c：コードを英数字62文字で作り、`resolve` の引数がオプションと間違えられないようにする

- わかったこと：`HashCodeGenerator` が作るコードは、およそ64個に1個が `-` で始まる（`notes/special-characters-in-url-and-shell.md`）。`Cli.run(["resolve", "-ZvehWG"])` を呼ぶと、`argparse` が `-ZvehWG` をオプションとして読み、`the following arguments are required: code` を出して `SystemExit: 2` になる。`Cli.run(["resolve", "--", "-ZvehWG"])` なら引ける。ADR 0007 で「手当ては T9 で決める」としていたが、T9a では決めていなかった
- わかったこと（打ち合わせで試した）：`-h` で始まるコード（`-hAbcde` など）を `resolve` すると、`argparse` がエラーにせずヘルプを出し、終了コード 0 で終わる。スクリプトから呼ぶと、URL の代わりにヘルプの文章を受け取ってしまう
- 使う側：`ShortenUrl.execute` が `HashCodeGenerator.generate(url)` を呼び、返ってきたコードを `Cli` が表示する。利用者はそのコードを `resolve` に渡す
- 考えた案：
  - A1. `_build_parser` で、`resolve` のサブパーサーに `prefix_chars="+"` を渡す。`-` で始まる引数を値として読むが、`resolve` のヘルプが `+h` になる
  - A2. `Cli.run` が `resolve` の後ろに `--` を差し込んでから `parse_args` に渡す。`argparse` の読み方を `run` が裏で書き換えることになる
  - A3. `code` を `nargs=argparse.REMAINDER` にする。試したら `-` で始まる引数を受け取れず、引数なしや2つでも通ってしまったので使えない
  - B. 利用者に `resolve -- -4aV1sS` と `--` を打ってもらう。Unix の作法だが、利用者が毎回気をつけることになる（`yt-dlp` は `-` で始まる動画 ID にこの方法をとっている）
  - C. `HashCodeGenerator` が、先頭が `-` のコードを作らないようにする
  - D. base64 にした文字列から `-` を取り除き、63種類の文字にする
  - E. HMAC の結果を62進数で書き表し、英数字62文字だけでコードを作る
- 触るファイル：
  - `tests/test_adapters_ca.py`：Claude が、使う文字のテストを英数字だけに直し、7文字のテストを100個の URL で確かめる形にする（Red）
  - `src/shortener/adapters.py`：Green で `HashCodeGenerator.generate` を直す
  - `adr/0007-code-from-hmac-with-fixed-salt.md`：「urlsafe base64 の先頭7文字」「64種類」の記述を直す（レトロで）
  - `Cli` と usecases は変わらない
- Test List：
  - [x] `generate` が返すコードは、英大文字・英小文字・数字だけでできている（100個の URL で確かめる。前からある「英数字とハイフンとアンダースコアだけ」のテストを直す）
  - [x] `generate` が返すコードは7文字（100個の URL で確かめる。前は1つの URL だけで確かめていた）
- 決めたこと：
  - E にする。HMAC の結果32バイトを1つの整数とみなし、62で割った余りを7回取って、`A-Z a-z 0-9` の62文字に当てはめる。base64 は使わない
  - 最初から使う文字を決めて、その文字だけで書き表す。記号が1つもないので、URL でも、シェルでも、`argparse` でも引っかからない。`Cli` は変わらない
  - 7文字で約3.5兆通り（64種類のときは約4.4兆）
  - クラス名は `HashCodeGenerator` のまま。`generate` は「HMAC を取る」と「32バイトを文字にする」の2段で、変わるのは2段目だけ。base64 もハッシュではなく、バイトを文字で書き表す方法の1つ
  - シェルは `-4aV1sS` をそのまま `Cli` に渡している。読み間違えるのは `Cli` の中の `argparse`。`!#$%&?` のように、シェルが値を変えてしまう記号とは原因の場所が違う
- まだ決めていないこと：なし
- 作りながら直したこと：
  - 最初は D にして、Green で `[:CODE_LENGTH]` で7文字を切り出してから `replace("-", "")` で `-` を消した。切り出した7文字に `-` が入っていると6文字以下になったが、7文字のテストが1つの URL（コードに `-` が入らないもの）でしか確かめていなかったので通ってしまった。シェルで `https://example.com/17` を短縮したら `4aV1sS`（6文字）が出て気づいた。7文字のテストを100個の URL で確かめる形にした
  - `-` を消してから7文字を切り出せば7文字になり、ぶつかりやすさも63種類で均等に作ったときと変わらない（2文字に縮めて 63² × 200 個作ったら、3969 通りがどれもおよそ200回ずつ出た）。ただ、「base64 で出してから `-` を消す」のは後始末に見えるので、最初から62文字で書き表す E にした
- Refactor で直したこと：なし

### T10：保存先を JSON ファイル版に替えても、usecases は変わらない

- 使う側：
  - `ShortenUrl.execute` が `UrlRepository.find_code(url)` と `UrlRepository.save(code, url)` を呼ぶ
  - `ResolveUrl.execute` が `UrlRepository.find(code)` を呼ぶ
  - 本番では、main の `create_cli()` が `InMemoryUrlRepository()` の代わりに `JsonFileUrlRepository(path=...)` を作り、`ShortenUrl` と `ResolveUrl` の両方に渡す
- 作るもの：`JsonFileUrlRepository`（adapters の `adapters.py`）。`InMemoryUrlRepository` と同じ3つのメソッド `save` / `find` / `find_code` を持つ。`UrlRepository`（Protocol）は変えない
- 入力が流れ着く先：利用者が `shorten` に渡した URL の文字列は、`Url` の検査を通ったあと、JSON ファイルに書かれる。次に別のプログラムとして起動した `resolve` が、そのファイルから読み、標準出力に出す
- 触るファイル：
  - `tests/test_adapters_ca.py`：Claude が `JsonFileUrlRepository` の Red のテストを足す。ファイルは pytest の `tmp_path`（テストごとに作られる空の一時ディレクトリ）の中に作る
  - `tests/test_usecases_ca.py`：Claude が、`ShortenUrl` と `ResolveUrl` に `JsonFileUrlRepository` を渡すテストを足す
  - `src/shortener/adapters.py`：Green で `JsonFileUrlRepository` を足す
  - `src/shortener/main.py`：`create_cli()` で保存先を `JsonFileUrlRepository` に替える。テストは書かず、シェルで `shorten` から `resolve` まで通ることを確かめる
  - `README.md`：「実行方法」に `SHORTENER_DATA_FILE` を足し、`resolve` から見えないという注意書きを消す
  - `src/shortener/usecases.py`：変わらない。変わったら、このチケットの確かめたいことが崩れている
- Test List：
  - [x] `save("abc123", URL)` したあと、同じインスタンスの `find("abc123")` が URL を返す
  - [x] `save` したインスタンスとは別に、同じパスで `JsonFileUrlRepository` をもう1つ作る。そちらの `find("abc123")` が URL を返す（プログラムを起動し直した状態を、2つのインスタンスで作る）
  - [x] ファイルがまだないパスで `JsonFileUrlRepository` を作ると、そのパスにファイルができる
  - [x] 作ったばかりの `JsonFileUrlRepository` の `find("nothing")` は `None` を返す
  - [x] `save` しておいた URL を `find_code` に渡すとコードが返り、`save` していない URL なら `None` が返る
  - [x] `save` が書き込みの途中で失敗しても、ファイルは前の中身のまま読める。途中で失敗させるために、JSON にできない値（`object()`）を URL として渡す。`json.dump` は、書けるところまでファイルに書いてから `TypeError` を投げる（Claude のシェルで試したら、ファイルに `{"abc123": "https://example.com", "bad": ` が残った）
  - [x] `ShortenUrl` と `ResolveUrl` に、同じパスの別々の `JsonFileUrlRepository` を渡す。`ShortenUrl.execute` で返ってきたコードを `ResolveUrl.execute` に渡すと、元の URL が返る
- 決めたこと：
  - ファイルのパスは、環境変数 `SHORTENER_DATA_FILE` から main が読む。ソースに書かない。Lambda などでも、パスは環境変数で渡すのがふつうのため。設定されていないか空なら、`SHORTENER_SALT` と同じく、main がメッセージを標準エラー出力に出して終了コード 1 で止まる
  - ファイルは `src` の中に置かない。`src` は git で管理しているので、データがコミットに混ざる。Linux のアプリのデータは、XDG Base Directory の決まりで `$XDG_DATA_HOME/<アプリ名>/`（設定されていなければ `~/.local/share/<アプリ名>/`）に置くのがふつう
  - `JsonFileUrlRepository` は `__init__` のキーワード引数 `path`（`str`）でパスを受け取る。環境変数から読んだ値は `str` なので、そのまま渡せる。扱いが面倒になったら `pathlib.Path` に変える
  - ファイルがなければ、`__init__` で作る。`save` / `find` / `find_code` を呼ぶときには、ファイルがあることを事前条件にする
  - 書き込みは原子的にする。`save` が途中で失敗しても、ファイルは前の中身のまま残り、半分だけ書かれた状態にならない
  - 暗号化はしない。機密の情報を保存しないため。クラウドに置くなら、保存先のサービスが暗号化する
- 別のチケットに積んだこと：
  - 2つの `shorten` が同時に動くと、片方の書いた1件が消える（lost update）。トランザクションの設計になるので T14 に積んだ。原子的に書いても防げない。2つの書き込みはどちらも最後まで終わっているため
  - ファイルの権限を `600`（持ち主だけが読み書きできる）にする。T15 に積んだ
  - `resolve` のときに `generate(url)` を計算し直し、コードと合うかを確かめて、ファイルの書き換えを見つける。`ResolveUrl` がコード生成器を受け取ることになり usecases が変わるので、T16 に積んだ
- 決めたこと（作りながら決めた）：
  - JSON の中身は、`InMemoryUrlRepository._table` と同じ `{"コード": "URL"}` にする
  - ファイルは、`save` / `find` / `find_code` が呼ばれるたびに読む。`__init__` で1回だけ読むと、ほかのプログラムがあとから書いた分が見えないため
  - 原子的に書くために、`_write` は同じディレクトリの `<パス>.tmp` に書き終えてから、`os.replace` で本物の名前に付け替える。`/tmp` など別のディスクに `.tmp` を作ると、付け替えではなくなる
  - `open` には `encoding="utf-8"` を書く。`json.dump` の `ensure_ascii` は既定の `True` のままにし、日本語は `\uXXXX` で書かれる
  - `__init__` でファイルを作るとき、中身を `{}` にする。空のファイルは `json.load` で `json.JSONDecodeError` になるため
- 別のチケットに積んだこと（作りながら見つけた）：
  - `SHORTENER_DATA_FILE` のディレクトリがないと、`__init__` の `_write` が `FileNotFoundError: ... urls.json.tmp` を出す。XDG の `~/.local/share/shortener/` は、最初はないのでここに当たる。T17 に積んだ
  - ファイルが壊れていると（中身が `{"abc` など）、`resolve` が `json.decoder.JSONDecodeError: Unterminated string ...` を出す。T18 に積んだ
  - どちらも終了コードは 1 になるが、利用者にトレースバックが見える。T10 で確かめたいのは「保存先を替えても usecases が変わらない」なので、T10 では手当てしない
- 確かめた結果（Claude のシェルで `python -m shortener.main` を打った。`SHORTENER_SALT=dev-salt`）：
  - `shorten https://example.com/very/long/path` → `E8YKd3Q`、終了コード 0。もう一度打っても `E8YKd3Q`
  - 別に起動した `resolve E8YKd3Q` → `https://example.com/very/long/path`、終了コード 0。T9a から持ち越していた「`shorten` で書き留めた URL が `resolve` から見えない」が解決した
  - `resolve abc1234` → `コードが見つかりません: abc1234`、終了コード 1
  - `SHORTENER_DATA_FILE` なし・空 → `環境変数 SHORTENER_DATA_FILE が存在しません`、終了コード 1
  - ファイルの中身は `{"E8YKd3Q": "https://example.com/very/long/path"}`。`.tmp` のファイルは残らない
- まだ決めていないこと：
  - ファイルから読んだ URL をそのまま信じてよいか。ファイルを手で書き換えれば、`Url` の検査を通っていない文字列（T13 の制御文字など）も `resolve` の出力に出せる。T16 で書き換えは見つけられるようになるが、`shorten` から正規に入った制御文字は T13 でふさぐ
- 作りながら直したこと（ユーザーの Green を Claude が直した）：
  - `__init__` でファイルを作っていなかったので、最初の `find_code` が `FileNotFoundError` になった。ファイルがなければ `{}` を書くようにした
  - `save` が、いつも `{}` を返す `_create_tmp_table()` から始めていたので、`save` のたびに前の分が消えた。`_load()` で前の中身を読んでから1件足すようにした
  - `save` が `"w"` で本物のファイルを直接開いていた。`"w"` は開いた瞬間に中身を空にするので、書き込みの途中で失敗すると半分だけのファイルが残った。`.tmp` に書いてから `os.replace` で付け替える `_write` にした
  - `find` が `loaded[code]` で引いていたので、コードがないと `KeyError` になった。`.get(code)` にした
  - `find_code` が `for saved_code, saved_url in loaded:` で回していた。`dict` をそのまま回すとキーだけが出てくるので、`"abc123"` を2つに分けようとして `ValueError` になった。`.items()` にした
  - `find` と `find_code` に同じ3行（開いて `json.load`）があったので、`_load` にまとめた
  - import に `os` を足し、`hmac` / `json` / `os` / `string` のアルファベット順にそろえた

### T17：`SHORTENER_DATA_FILE` のディレクトリがないとき、トレースバックを出さずに止まる

- 今起きること（Claude のシェルで、`SHORTENER_DATA_FILE=.../nodir/urls.json` にして `shorten https://example.com` を打った。`nodir` は存在しない）：
  - main の `create_cli()` が `JsonFileUrlRepository(path=...)` を作る
  - `JsonFileUrlRepository.__init__` は、ファイルがないので `self._write({})` を呼ぶ
  - `_write` の `open(tmp_path, "w", ...)` が `FileNotFoundError: [Errno 2] No such file or directory: '.../nodir/urls.json.tmp'` を投げる
  - main は `ValueError` しか `except` していないので、トレースバックが出る。終了コードは 1
- いつ当たるか：XDG の決まりどおり `SHORTENER_DATA_FILE=~/.local/share/shortener/urls.json` にすると、`~/.local/share/shortener/` は最初は存在しないので、初めて起動した利用者がここに当たる。パスを打ち間違えたときも当たる
- 使う側：main の `create_cli()` が `JsonFileUrlRepository(path=SHORTENER_DATA_FILE)` を呼ぶ。`__main__` のブロックが `create_cli()` の例外を受けて、メッセージと終了コードに変える
- 入力が流れ着く先：`SHORTENER_DATA_FILE` の値は、`open` と `os.replace` に渡るファイルのパスになる。この値は `shorten` に渡される URL とは違い、プログラムを起動する人が自分で設定する
- 触るファイル：
  - `tests/test_adapters_ca.py`：Claude が Red のテストを足す。`tmp_path / "nodir" / "urls.json"` のように、存在しないディレクトリの中のパスを渡す
  - `src/shortener/adapters.py`：Green で `JsonFileUrlRepository.__init__` を直す
  - `README.md`：「実行方法」の「ディレクトリは作らないので、先に `mkdir -p` で作っておく」を消す
  - `src/shortener/main.py`：変わらない
- Test List：
  - [x] 存在しないディレクトリの中のパス（`tmp_path / "nodir" / "urls.json"`）で `JsonFileUrlRepository` を作ると、ディレクトリとファイルができる
  - [x] 2段続けて存在しないパス（`tmp_path / "a" / "b" / "urls.json"`）でも、ディレクトリとファイルができる。初めて使うマシンでは `~/.local/share/` もないことがある
  - [x] 作ったディレクトリ（ファイルのすぐ上のディレクトリ）の権限が `700` になる
  - [x] 権限 `755` のディレクトリがもうあるとき、その中のパスで作ると、ファイルはでき、ディレクトリの権限は `755` のまま変わらない
  - [x] 作ったあと、`save` したコードを `find` で引ける（作ったディレクトリに書き込める）
  - [x] ディレクトリを含まないパス（`"urls.json"`）なら、今いるディレクトリに作る。Green を書くときに見つけて足した
- 決めたこと：
  - ディレクトリがなければ、`JsonFileUrlRepository.__init__` が作る。あれば、そのまま使う。利用者に `mkdir -p` を打たせない
  - `SHORTENER_DATA_FILE` は残す。毎回打つのが面倒なので、`.env` に書いて `uv run --env-file` で渡す（T19）
  - 作るディレクトリの権限は `700`（持ち主だけ）。ディレクトリでは `x` がないと中のファイルを開けないので、ファイルと同じ `600` にはしない。Claude のシェルで `mode=0o600` のディレクトリに `urls.json.tmp` を開くと `PermissionError` になった
  - もうあるディレクトリの権限には触らない
  - ファイルの権限 `600` は T15 に残す
  - `/root/shortener` のように、自分に書き込み権限がない場所の下で起きる `PermissionError` は扱わない。`SHORTENER_DATA_FILE` を設定するのは起動する本人で、そういう場所は指定しないため
  - `JsonFileUrlRepository` の動きとして、`tests/test_adapters_ca.py` でテストする。main は変わらない
- 知っておくこと：`os.makedirs("x/y/z", mode=0o700)` で `mode` が効くのは、いちばん奥の `z` だけ。途中の `x` と `x/y` は、Claude のシェル（umask `0022`）では `755` になった
- 作りながら決めたこと（ユーザーに頼まれて、Green は Claude が書いた）：
  - `__init__` で `os.path.dirname(self._path)` を取り、`os.makedirs(directory, mode=0o700, exist_ok=True)` で作る。`exist_ok=True` なので、もうあるディレクトリでは何もせず、権限にも触らない
  - `"urls.json"` のようにディレクトリを含まないパスでは、`os.path.dirname` が `""` を返す。`os.makedirs("")` は `FileNotFoundError: [Errno 2] No such file or directory: ''` を投げるので、`if directory:` で飛ばす
- 確かめた結果（Claude のシェルで、`SHORTENER_DATA_FILE` だけコマンドの先頭で `.../t17/shortener/urls.json` に替えて打った。`t17` も `shortener` もない状態から）：
  - `shorten https://example.com/very/long/path` → `ucpJ5q7`、終了コード 0。トレースバックは出ない
  - 作られたディレクトリの権限は、`t17` が `755`、`shortener` が `700`。`mode` が効くのはいちばん奥だけ

### T19：環境変数を `.env` に書き、`uv run --env-file` で渡せる（T17 の前にやる）

- きっかけ：T17 の打ち合わせで、ユーザーが「`SHORTENER_DATA_FILE` は残すが、いちいち設定するのが面倒」と言った
- 仕組み：`uv run --env-file <ファイル>` は、ファイルを1行ずつ読み、`名前=値` を環境変数に足してから Python を起動する。main は今までどおり `os.getenv` で読むだけなので、`main.py` は変わらない
- Claude のシェルで確かめた動き：
  - `#` で始まる行はコメントとして飛ばす。`"..."` で囲んだ値は引用符を外す
  - `${HOME}` と `$HOME` は展開される。`~` は展開されない
  - 同じ名前をコマンドの先頭でも渡すと、そちらが使われる（`FOO=from-shell uv run --env-file ...` → `from-shell`）
  - 値が入るのは、`uv` が起動した Python の中だけ。打っているシェルには残らない
- 触るファイル：
  - `.gitignore`（リポジトリの一番上）：`.env` を足す
  - `README.md`：「実行方法」を `.env` と `uv run --env-file` を使う形に書き換える
  - `10_url_shortener_clean_architecture/.env`：ユーザーが作る。git には入らない
- 決めたこと：
  - `python-dotenv` は使わない。依存ライブラリが増え、main で `load_dotenv()` を呼ぶことになるため
  - `.env` は `.gitignore` に入れる。ソルトがコミットに入ると、`urls.json` を書き換えた人が合うコードを計算でき、T16 の書き換えの検出が効かなくなる
  - README のソルトは `<自分で決めたソルト>` にする。前の README に書いていた `dev-salt` は git の履歴に残っているので、本当に使うソルトにはしない
  - `.env` の権限は `600` にする。ユーザーが作った `.env` は `644` で、同じマシンのほかの利用者もソルトを読めた。`chmod 600` は git に入らないので、README に手順として書く
- 確かめること（ユーザーが Dev Container のシェルで打つ）：
  - [x] `git status` に `.env` が出てこない
  - [x] `uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main shorten https://example.com/very/long/path` がコードを出し、終了コード 0
  - [x] 出てきたコードを `resolve` に渡すと、元の URL が出る
- 確かめた結果：
  - ユーザーが `secrets.token_urlsafe(32)` でソルトを作って `.env` に書いた。Claude は値を見ずに、43 文字で `dev-salt` でないことだけを確かめた
  - Claude のシェルで、`SHORTENER_DATA_FILE` だけコマンドの先頭で作業用のパスに替えて打った。`shorten https://example.com/very/long/path` → `ucpJ5q7`、`resolve ucpJ5q7` → 元の URL。どちらも終了コード 0
  - `chmod 600` のあとも、`uv` は `.env` を読めた（持ち主の `vscode` として動くため）

### T18：JSON ファイルが壊れていて読めないとき、トレースバックを出さずに止まる

ユーザーに「残りチケットも殲滅していいよ」と任されたので、T18 からは打ち合わせの決定も Green も Claude が行った。

- 今起きること：`urls.json` の中身が `{"abc` だと、`resolve` が `json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 2 (char 1)` のトレースバックを出す（T10 で確かめた）
- 使う側：`ShortenUrl.execute` が `find_code` / `save` を、`ResolveUrl.execute` が `find` を呼ぶ。どれも `JsonFileUrlRepository._load` でファイルを読む。`Cli.run` が例外を受けて、メッセージと終了コードに変える
- 入力が流れ着く先：ファイルの中身は、`shorten` で書いた URL か、手で書き換えられたもの。読めない中身を読んだら、それ以上先へ流さない
- 壊れ方（Claude のシェルで `_load` に食わせて確かめた）：
  - JSON の途中で切れている（`{"abc`）→ `json.JSONDecodeError`
  - UTF-8 として読めないバイト（`b"\xff"`）→ `UnicodeDecodeError`
  - JSON として正しいが `dict` でない（`[]`）→ `find` の `.get` が `AttributeError`
  - 値が文字列でない（`{"abc123": 1}`）→ `find` が `1` を返し、`resolve` が `1` を出す
- 触るファイル：
  - `tests/test_adapters_ca.py`・`tests/test_cli_ca.py`：Claude が Red のテストを足す
  - `src/shortener/usecases.py`：保存先が読めないことを表す例外を足す
  - `src/shortener/adapters.py`：`JsonFileUrlRepository._load`
  - `src/shortener/cli.py`：`Cli.run`
- Test List：
  - [x] 中身が `{"abc` のファイルで `find` を呼ぶと `UrlRepositoryError` が投げられ、メッセージにファイルのパスが入る
  - [x] UTF-8 として読めないファイルでも `UrlRepositoryError`
  - [x] 中身が `[]` のファイルでも `UrlRepositoryError`
  - [x] 中身が `{"abc123": 1}` のファイルでも `UrlRepositoryError`
  - [x] `find_code` と `save` も、壊れたファイルでは `UrlRepositoryError` を投げる（`save` はファイルを上書きしない）
  - [x] 保存先が `UrlRepositoryError` を投げると、`Cli.run` の `shorten` と `resolve` はメッセージを標準エラー出力に出して 1 を返す
- 決めたこと：
  - 例外クラス `UrlRepositoryError` は usecases の `usecases.py` に、`UrlRepository`（Protocol）と並べて置く。「保存先が読めないときはこれを投げる」も Protocol の約束に入るため。domain の `InvalidUrlError`・`CodeNotFoundError` は利用者の入力についての決まりで、ファイルが壊れたことは domain の知ることではない
  - `Cli` は adapters の `JsonFileUrlRepository` を知らないまま、usecases の `UrlRepositoryError` だけを `except` する
  - 壊れたファイルを直したり消したりはしない。`save` で上書きすると、手で直せば戻せたはずの中身が消える
  - 利用者へのメッセージは `保存先のファイルを読めません: <パス>（<理由>）`
- Green で書いたこと：
  - `JsonFileUrlRepository._load` が `ValueError` を `except` し、`UrlRepositoryError` に変えて投げる。`json.JSONDecodeError` と `UnicodeDecodeError` は、どちらも `ValueError` を継承している
  - `json.load` のあとで、`dict` であることと、キーと値がどれも `str` であることを確かめる
  - `save` も `_load` から始まるので、壊れたファイルでは書く前に `UrlRepositoryError` が出て、ファイルは上書きされない
  - `Cli.run` の `shorten` と `resolve` が、それぞれ `UrlRepositoryError` を `except` する
- 確かめた結果（Claude のシェルで、`SHORTENER_DATA_FILE` だけ作業用のパスに替えて打った）：
  - 中身 `{"abc` で `resolve abc1234` → `保存先のファイルを読めません: .../urls.json（Unterminated string starting at: line 1 column 2 (char 1)）`、終了コード 1
  - 中身 `[]` で `resolve` → `保存先のファイルを読めません: .../urls.json（{"コード": "URL"} の形ではありません）`、終了コード 1
  - 中身 `[]` で `shorten https://example.com` → 同じメッセージで終了コード 1。ファイルは `[]` のまま

### T15：JSON ファイルの権限を `600` にし、ほかの利用者が読み書きできないようにする

- 今起きること：`_write` は `open(tmp_path, "w")` で `.tmp` を作り、`os.replace` で本物の名前に付け替える。`open` で作るファイルの権限は umask で決まり、umask `0022` では `644`（ほかの利用者も読める）になる
- 使う側：`JsonFileUrlRepository.__init__`（ファイルがないとき）と `save` が `_write` を呼ぶ
- 入力が流れ着く先：ファイルには、利用者が `shorten` に渡した URL が書かれる。ほかの利用者が書き換えられると、`resolve` の出力に好きな文字列を出せる（`notes/json-file-holes.md` の3節）
- Claude のシェルで確かめたこと：
  - `os.replace("c.tmp", "b.json")` のあと、`b.json` の権限は `c.tmp` の権限（`600`）になる。前の `b.json` の権限（`644`）は残らない
  - `os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)` の `0o600` は、ファイルを新しく作るときだけ効く。前の `.tmp` が `644` で残っていると、`644` のまま開く
- 触るファイル：
  - `tests/test_adapters_ca.py`：Claude が Red のテストを足す
  - `src/shortener/adapters.py`：`JsonFileUrlRepository._write`
- Test List：
  - [x] `__init__` で作ったファイルの権限が `600`
  - [x] 権限 `644` のファイルがもうあるとき、`save` のあとは `600` になる
  - [x] 権限 `644` の `.tmp` が前の失敗で残っていても、`save` のあとファイルは `600` になる
- 決めたこと：
  - `.tmp` を権限 `600` で作ってから中身を書く。`os.replace` で付け替えると、本物のファイルも `600` になる。書いたあとで `chmod` すると、書いてから `chmod` するまでのあいだ、ほかの利用者に読める
  - 前の `.tmp` が残っていたときのために、開いたあと `os.fchmod` でも `600` にする
  - もうあるファイルが `644` でも、`save` で `600` に替える。`_write` は毎回新しいファイルを作って付け替えるので、前のファイルの権限を写す処理を書かない限り、権限は `.tmp` のものになる。ディレクトリ（T17）と違い、このファイルはこのプログラムが毎回書き直すものなので、権限もこのプログラムが決める
- Green で書いたこと：
  - `_write` が `.tmp` を `os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)` で開き、`os.fchmod(fd, 0o600)` で付け直してから、`open(fd, "w", encoding="utf-8")` で中身を書く
- テストを直したこと：残った `.tmp` のテストは、最初 `os.fchmod` を外しても通った。ファイルがないので `__init__` の `_write` が残った `.tmp` を先に使い（`644` のまま付け替え）、`save` のときには `.tmp` がもう新しく作られていたため。先に `urls.json` を置いて、`__init__` が書かないようにした。直したあとは、`os.fchmod` を外すと落ちることを確かめた
- 確かめた結果：Claude のシェルで、`SHORTENER_DATA_FILE` を作業用のパスにして `shorten https://example.com` を打つと、`urls.json` は `600` だった
- 気をつけること：前から使っている `urls.json` が `644` でも、次に `shorten` で新しい URL を書き留めたときに `600` になる

### T13：制御文字（ESC・改行など）の入った URL は受け付けない

- 今起きること（`notes/injection-through-input.md` の4〜6節）：
  - `Url("https://example.com/a\x1b]0;hacked\x07b")` が通る。`resolve` で `print` すると、端末が ESC から始まる並びを命令として読む
  - 改行の入った URL を `resolve` すると、出力が2行になる
  - T11 で `Location` ヘッダーに入れると、改行のあとが別のヘッダーとして読まれる
- 入力が流れ着く先：`shorten` に渡した URL は、`Url` の検査 → JSON ファイル → `resolve` の標準出力（端末）、または T11 の `Location` ヘッダーへ流れる。もう1つ、検査に落ちた URL も `InvalidUrlError` のメッセージとして `Cli` が標準エラー出力（端末）に出す
- 触るファイル：
  - `tests/test_domain_ca.py`・`tests/test_cli_ca.py`：Claude が Red のテストを足す
  - `src/shortener/domain.py`：`Url.__post_init__`
  - `src/shortener/cli.py`：エラーメッセージの出し方
- Claude のシェルで `str.isprintable()` を確かめた：
  - `False`：`\x1b`（ESC）、`\n`、`\x7f`（DEL）、`\x85`（NEL）、` `（行区切り）、`‮`（文字の向きを右から左に変える）、`​`（幅のない空白）、`　`（全角空白）
  - `True`：半角空白、`https://例え.jp/パス`
- Test List：
  - [x] `Url` に ESC・`\n`・`\r\n`・DEL・` `・`‮` の入った文字列を渡すと `InvalidUrlError`
  - [x] `Url("https://例え.jp/パス")` は通る（日本語を落とさない柵）
  - [x] `Cli.run` に ESC の入った URL を `shorten` させると 1 を返し、標準エラー出力に ESC そのものは出ず、`\x1b` と書かれる
  - [x] `Cli.run` に ESC の入ったコードを `resolve` させても、標準エラー出力に ESC そのものは出ない
- 決めたこと：
  - 検査は domain の `Url.__post_init__` に置き、`self.value.isprintable()` が `False` なら `InvalidUrlError`。制御文字の入った URL は、どの入口（CLI・HTTP）から来ても正しい URL ではないので、domain の決まりにする。`Cli` で表示する前に検査すると、T11 の `Location` ヘッダーで同じ検査をもう一度書くことになる
  - 制御文字（Unicode の分類 `Cc`）だけでなく、`isprintable()` が `False` になるもの全部を断る。` ` は改行として扱う部品があり、`‮` は表示の順番を入れ替えて、別の URL に見せられる
  - 半角空白は断らない。`isprintable()` が `True` で、端末やヘッダーで命令として読まれないため
  - `Cli` は、利用者が渡した文字列をエラーメッセージに入れるとき、`isprintable()` が `False` の文字を `\x1b` のような書き方に変えてから出す。`InvalidUrlError` のメッセージには、断った URL がそのまま入っているため
  - `resolve` の標準出力に出す URL は変えない。スクリプトが受け取る値を変えないため。ファイルを書き換えて入れられた制御文字は、T16 で見つける
- Green で書いたこと：
  - `Url.__post_init__` の最初で `self.value.isprintable()` を確かめ、`False` なら `InvalidUrlError(self.value)`
  - `cli.py` に `_printable(text)` を足した。`isprintable()` が `False` の文字を `char.encode("unicode_escape").decode("ascii")` で `\x1b` のような書き方に変え、ほかの文字（日本語も）はそのまま残す。`Cli.run` の4つのエラーメッセージで、例外のメッセージを `_printable(str(e))` に通す
- 確かめた結果（Claude のシェル）：
  - `shorten $'https://example.com/a\e]0;hacked\ab'` → `不正な URL です: https://example.com/a\x1b]0;hacked\x07b`、終了コード 1。ESC そのものは出ない
  - サブコマンドの位置に ESC を入れると、argparse が `invalid choice: '\x1b[2J'` と出す。argparse は値を `repr` で書くので、もともと ESC そのものは出ない

### T16：`resolve` のときに `generate(url)` を計算し直し、コードと合わなければ、ファイルが書き換えられたとみなす

- 今起きること：`urls.json` の `"abc1234": "https://example.com"` を手で `"abc1234": "https://evil.example.com"` に書き換えると、`resolve abc1234` が `https://evil.example.com` を出す。T15 でほかの利用者は書き換えられなくなったが、持ち主本人は書き換えられる
- 見つけ方（`notes/json-file-holes.md` の3節）：コードは、ソルトを鍵にした URL の HMAC から作っている（0011）。`resolve` のときに `generate(url)` を計算し直してコードと比べれば、書き換えがわかる。ソルトを知らない人は、計算の合うコードと URL の組を作れない
- 使う側：`Cli.run` の `resolve` が `ResolveUrl.execute(code)` を呼ぶ。`ResolveUrl` はいま保存先だけを受け取っている
- 触るファイル：
  - `tests/test_usecases_ca.py`・`tests/test_cli_ca.py`：Claude が Red のテストを足し、`ResolveUrl(...)` の呼び出しに `generator=` を足す
  - `src/shortener/domain.py`：書き換えを表す例外を足す
  - `src/shortener/usecases.py`：`ResolveUrl`
  - `src/shortener/cli.py`：`Cli.run`
  - `src/shortener/main.py`：`ResolveUrl` に `ShortenUrl` と同じ `HashCodeGenerator` を渡す
- Test List：
  - [x] 保存先に `"xyz789"` → URL を書いておき、いつも `"abc123"` を返す生成器を渡した `ResolveUrl` で `"xyz789"` を引くと、`UrlTamperedError` が投げられ、メッセージに `"xyz789"` が入る
  - [x] `HashCodeGenerator` と `JsonFileUrlRepository` で短縮したあと、ファイルの URL を書き換えると、`resolve` が `UrlTamperedError` を投げる
  - [x] 保存先が `UrlTamperedError` になると、`Cli.run` の `resolve` はメッセージを標準エラー出力に出して 1 を返し、書き換えられた URL を標準出力に出さない
- 決めたこと：
  - 例外クラス `UrlTamperedError` は domain の `domain.py` に、`CodeNotFoundError` と並べて置く。「コードは URL から作ったものと合う」は、コードと URL の組についての決まりで、`CodeNotFoundError` と同じく `ResolveUrl` が投げる
  - `ResolveUrl` は `__init__` でキーワード引数 `generator` を受け取る。`ShortenUrl` と同じ `CodeGenerator`（Protocol）
  - 合わなかったときは、書き換えられた URL を表示しない。メッセージにはコードだけを入れる
  - `ShortenUrl` は変えない。`find_code` で見つかったコードが計算と合わなくても、そのまま返す。そのコードは `resolve` で止まる
  - ソルトを替えると、前に作ったコードはどれも計算と合わなくなり、`resolve` で書き換えとみなされる。ソルトを替えるときは `urls.json` を作り直す。README に書く
- Red：テストを足した時点で、`from shortener.domain import ... UrlTamperedError` が `ImportError` になり、`test_usecases_ca.py` が集められずに落ちた
- Green で書いたこと：
  - `domain.py` に `UrlTamperedError` を足した
  - `ResolveUrl.__init__` が `generator` を受け取り、`execute` が `find` のあとで `self._generator.generate(url) != code` なら `UrlTamperedError(code)` を投げる
  - `Cli.run` の `resolve` が `UrlTamperedError` を受け、`保存先の URL が書き換えられています: <コード>` を出して 1 を返す
  - main の `create_cli()` が `HashCodeGenerator` を1つ作り、`ShortenUrl` と `ResolveUrl` の両方に渡す
- テストで直したこと：`ResolveUrl(repository=...)` の呼び出しすべてに `generator=` を足した。`test_cli_ca.py` は、保存先を受け取って組み立てる `make_cli_with(repository)` にまとめた
- 確かめた結果（Claude のシェル）：
  - `shorten https://example.com/very/long/path` → `ucpJ5q7`、`resolve ucpJ5q7` → 元の URL、終了コード 0
  - `urls.json` の URL を `https://evil.example.com` に書き換えて `resolve ucpJ5q7` → `保存先の URL が書き換えられています: ucpJ5q7`、終了コード 1。書き換えられた URL は出ない
  - 書き換える前のファイルでも、`SHORTENER_SALT` だけ替えて `resolve` すると、同じメッセージで終了コード 1。ソルトを替えると、前のコードはすべて書き換えとみなされる

### T12：作ったコードが、違う URL ですでに使われていたら例外を投げる

- 今起きること：`ShortenUrl.execute` は、`find_code` で見つからなければ `generate` でコードを作り、そのまま `save` する。違う URL が同じコードになると（ぶつかると）、前の URL を黙って上書きする。前の URL のコードを配った相手は、`resolve` で別の URL にたどり着く。T16 のあとは、上書きされた側を `resolve` すると計算が合わないので `UrlTamperedError` になる
- ぶつかる確率：62種類7文字で、10万件のうちどこかがぶつかるのは約0.14%（`notes/truncated-hash-collision.md`）
- ハッシュから作るので、作り直しても同じコードになる。作り直しはできない（同じノートの4節）
- 触るファイル：
  - `tests/test_usecases_ca.py`・`tests/test_cli_ca.py`：Claude が Red のテストを足す
  - `src/shortener/domain.py`：ぶつかったことを表す例外を足す
  - `src/shortener/usecases.py`：`ShortenUrl.execute`
  - `src/shortener/cli.py`：`Cli.run` の `shorten`
- Test List：
  - [x] いつも `"abc123"` を返す生成器で URL A を短縮したあと、URL B を短縮すると `CodeCollisionError` が投げられ、メッセージに `"abc123"` が入る。`find("abc123")` は A のまま
  - [x] `Cli.run` で同じことをすると、2回目はメッセージを標準エラー出力に出して 1 を返す
- 決めたこと：
  - 例外クラス `CodeCollisionError` は domain の `domain.py` に置く。「1つのコードは1つの URL にだけ使う」はコードと URL の組についての決まり（0019 の `UrlTamperedError` と同じ）
  - `ShortenUrl.execute` は、`generate` のあと `find(code)` で確かめ、見つかれば `CodeCollisionError(code)` を投げる。`find_code` で見つからなかったあとなので、見つかったのは違う URL
  - ぶつかった URL は短縮できないままにする。コードを長くするなどの逃げ道は、確率が低いので作らない
- Red：`test_usecases_ca.py` は `CodeCollisionError` を import できずに落ちた。`test_cli_ca.py` の新しいテストは、2回目の `shorten` が上書きして 0 を返し、`assert 0 == 1` で落ちた
- Green で書いたこと：
  - `domain.py` に `CodeCollisionError` を足した
  - `ShortenUrl.execute` が `generate` のあと `self._repository.find(code)` で確かめ、`None` でなければ `CodeCollisionError(code)` を投げる
  - `Cli.run` の `shorten` が受けて、`コードがほかの URL と重なりました: <コード>` を出して 1 を返す
- シェルでは確かめていない。本物の `HashCodeGenerator` でぶつかる2つの URL を探すには、数百万件の計算が要るため。テストの `FixedCodeGenerator` で確かめた

### T14：2つの `shorten` が同時に動いても、片方の書いた1件が消えない（lost update を防ぐ）

- 今起きること（Claude のシェルで、8つのプロセスが同じ `urls.json` に 20 件ずつ、別々のコードで `save` した）：
  - 160 件のうち、残ったのは 29 件だった（lost update）
  - `FileNotFoundError` が 47 回出た。プロセス A が `urls.json.tmp` を `os.replace` で付け替えたあと、プロセス B も同じ `.tmp` を付け替えようとして、もうなかった
  - `urls.json` が `json.decoder.JSONDecodeError: Extra data: line 1 column 211 (char 210)` で読めなくなった。2つのプロセスが同じ `urls.json.tmp` を同時に開いて書き、片方の書いた中身のうしろに、もう片方の書いた残りがくっついた。T10 の原子的な書き込みは、1つのプログラムが途中で止まる場合は守れるが、2つが同時に書く場合は守れていなかった
- 使う側：`ShortenUrl.execute` が `save` を呼ぶ。T11 の HTTP の入口はリクエストごとにスレッドで動くので、1つのプログラムの中でも `save` が同時に呼ばれる
- 触るファイル：
  - `tests/test_adapters_ca.py`：Claude が Red のテストを足す
  - `src/shortener/adapters.py`：`JsonFileUrlRepository`
- Test List：
  - [x] 8つのプロセスが、同じパスの `JsonFileUrlRepository` に 20 件ずつ別々のコードで `save` すると、例外は出ず、終わったあとで 160 件すべてを `find` で引ける
  - [x] 8つのスレッドで同じことをしても、160 件すべてを引ける（T11 のため）
  - [x] `JsonFileUrlRepository` を作ると、`urls.json.lock` が権限 `600` でできる
- 決めたこと：
  - `save` の「読む → 1件足す → 書く」のあいだ、ほかのプログラムやスレッドが書かないように、ロックを取る
  - ロックは `fcntl.flock` で、`<パス>.lock` というファイルに取る。`urls.json` そのものは `os.replace` で毎回別のファイルに入れ替わるので、ロックを取っても次の書き込みでは別のファイルになってしまう
  - `.lock` も権限 `600` で作る。中身は空のまま、消さずに残す。消すと、消したあとに別のプログラムが作り直した `.lock` と、前の `.lock` で、ロックが2つに分かれる
  - `__init__` でファイルを作るところも、ロックの中で「ないか」を確かめ直してから書く
  - `find` と `find_code` は読むだけなので、ロックを取らない。`os.replace` で入れ替わるので、読む側には前の中身か新しい中身のどちらかが見える
  - `fcntl` は Linux と macOS にしかない。このリポジトリは Dev Container（Linux）で動かすので、Windows は考えない
- Red：プロセスのテストもスレッドのテストも、`FileNotFoundError: [Errno 2] No such file or directory: '.../urls.json.tmp' -> '.../urls.json'` で落ちた。2回続けて走らせ、2回とも落ちた
- Green で書いたこと：
  - `_lock()` を `contextlib.contextmanager` で作った。`os.open(<パス>.lock, os.O_WRONLY | os.O_CREAT, 0o600)` で開き、`fcntl.flock(fd, fcntl.LOCK_EX)` でロックを取り、`with` を抜けると `os.close(fd)` でロックが外れる
  - `save` の「`_load` → 1件足す → `_write`」を `with self._lock():` の中に入れた
  - `__init__` の「ファイルがなければ `{}` を書く」も `with self._lock():` の中に入れた
  - `fcntl.flock` は、同じプログラムの中のスレッドどうしでも効く。`_lock()` を呼ぶたびに `os.open` で `.lock` を開き直すので、スレッドごとに別々に開いたファイルになり、ロックが取り合いになる
- 確かめた結果：Green のあとテストを5回続けて走らせ、5回とも通った。再現用のスクリプトでも 160 件すべてが残り、例外は出なかった

### T11：HTTP の入口

- 作るもの：README の要求5「入口を CLI に加えて HTTP（`http.server`）でも使える」。`Cli` と同じく、`ShortenUrl` と `ResolveUrl` を受け取って呼ぶだけの入口を、adapters に足す
- 操作：
  - `POST /shorten`（本文に URL）→ `201 Created`、本文にコード
  - `GET /<コード>` → `302 Found`、`Location` ヘッダーに元の URL。ブラウザーで開くと元の URL へ移る
- 使う側：新しく作る起動用のモジュールが、main と同じ組み立てで作ったユースケースを渡してサーバーを起動する
- 入力が流れ着く先：
  - `POST` の本文 → `ShortenUrl` → `Url` の検査（T13 で制御文字を断る）→ `urls.json`
  - `GET` のパス → `ResolveUrl` → `Location` ヘッダー → 利用者のブラウザー
  - リクエストの1行目 → `http.server` のログ（標準エラー出力）
- Claude のシェルで確かめた `http.server`（Python 3.11.13）の動き：
  - `BaseHTTPRequestHandler.send_header` は `("%s: %s\r\n" % (keyword, value)).encode('latin-1', 'strict')` で、値を確かめない。改行の入った値を渡すとヘッダーが切れる。T13 で `Url` が改行を断るので、`urls.json` を書き換えない限り届かない。書き換えは T16 で見つける
  - `latin-1` にない文字（日本語など）の入った値は `UnicodeEncodeError` になる
  - `log_message` は、制御文字を `\x1b` のような書き方に変えてから標準エラー出力に出す
- 触るファイル：
  - `tests/test_web_ca.py`（新しく作る）：Claude が Red のテストを書く
  - `src/shortener/web.py`（新しく作る）：HTTP の入口
  - `src/shortener/main.py`：ユースケースの組み立てを、`Cli` とサーバーで分け合えるようにする
  - `src/shortener/serve.py`（新しく作る）：サーバーを起動する
  - `README.md`・`DESIGN.md`
- Test List：
  - [x] `POST /shorten` に URL を送ると `201` と、本文にコードが返る
  - [x] そのコードで `GET /<コード>` すると `302` と、`Location` に元の URL が返る
  - [x] 保存先にないコードを `GET` すると `404`
  - [x] 不正な URL を `POST` すると `400`
  - [x] `\r\nSet-Cookie: x=1` の入った URL を `POST` すると `400` で、`Set-Cookie` ヘッダーは返らない
  - [x] 日本語の入った URL は、`Location` にパーセントエンコードして入る（`https://example.com/パス` → `https://example.com/%E3%83%91%E3%82%B9`）
  - [x] 本文が 4096 バイトより大きいと `413`。`Content-Length` がないと `411`
  - [x] コードがぶつかると `409`。保存先の URL が書き換えられていたら `500` で、`Location` は返らない。保存先を読めなければ `500`
  - [x] `POST /` や `GET /` など、ほかのパスは `404`
- 決めたこと：
  - `http.server` の `ThreadingHTTPServer` を継承した `ShortenerHttpServer` が、`__init__` で `ShortenUrl` と `ResolveUrl` を受け取って持つ。リクエストごとに作られる `ShortenerRequestHandler` は、`self.server` からユースケースを取り出す。ハンドラーは `http.server` が作るので、`__init__` に引数を渡せないため
  - ファイル名は `web.py` にする。`http.py` にすると、標準ライブラリの `http` と同じ名前になって紛らわしい
  - `POST` の本文は UTF-8 の文字列で、前後の空白と改行を `strip()` で落とす。`curl --data-binary @file` で末尾に改行が付いても通るようにする
  - 本文は 4096 バイトまで。`Content-Length` を見て、それより大きければ読まずに `413` を返す。大きな本文を送り続けてメモリを使い切らせる攻撃を防ぐ
  - 応答の本文は `text/plain; charset=utf-8`。エラーの本文には、利用者が送った文字列を入れない。決まった文言だけを返す
  - `Location` には、`urllib.parse.quote(url, safe=string.punctuation)` で、空白と ASCII 以外の文字だけをパーセントエンコードして入れる。ブラウザーは、ホスト名のパーセントエンコードもほどいて扱う（WHATWG URL Standard）
  - サーバーは `127.0.0.1` だけで待ち受ける。同じマシンの外からは使えない。外に出すときは、前に別のサーバー（リバースプロキシ）を置く前提
  - ポートは環境変数 `SHORTENER_PORT` で渡す。なければ `8000`
  - 組み立ては main の `create_usecases()` にまとめ、`create_cli()` と、サーバーを作る `create_server()` がそれを使う。起動は `python -m shortener.serve`
  - 短縮 URL を使ったフィッシング（だれかが悪いサイトを短縮して配る）は扱わない。短縮 URL のサービスがもともと持つ性質で、このチケットの外
- Red：`tests/test_web_ca.py` が `ModuleNotFoundError: No module named 'shortener.web'` で集められずに落ちた
- Green で書いたこと：
  - `web.py` に `ShortenerHttpServer`（`ThreadingHTTPServer` を継承）と `ShortenerRequestHandler`（`BaseHTTPRequestHandler` を継承）を作った
  - `do_POST`：パスが `/shorten` でなければ `404`。`Content-Length` を `int` にできなければ `411`、負か 4096 より大きければ読まずに `413`。本文を UTF-8 で読めなければ `400`。`ShortenUrl.execute` の例外を `400`（`InvalidUrlError`）・`409`（`CodeCollisionError`）・`500`（`UrlRepositoryError`）に変える
  - `do_GET`：パスから先頭の `/` を外したものをコードにする。空か `/` を含めば `404`。`ResolveUrl.execute` の例外を `404`（`CodeNotFoundError`）・`500`（`UrlTamperedError`・`UrlRepositoryError`）に変える。見つかれば `302` と `Location`
  - main に `create_usecases()` を作り、`create_cli()` と `create_server()` がそれを使う。`create_server()` は `SHORTENER_PORT` が数字でなければ `ValueError`
  - `serve.py` が `create_server()` を呼び、`serve_forever()` で待ち受ける。Ctrl+C で止まる
- テストで直したこと：最初はテストが 9 秒かかった。`server.shutdown()` は、`serve_forever` が `poll_interval`（既定 0.5 秒）ごとに見に来るまで待つため。テストでは `poll_interval=0.01` にして、0.8 秒になった
- `Content-Length` が `-1` だと、`self.rfile.read(-1)` が接続が切れるまで読み続ける。Green を書くときに気づき、負の値も `413` にした
- 確かめた結果（Claude のシェルで `SHORTENER_PORT=18765` にして `python -m shortener.serve` を起動し、curl で打った）：
  - `POST /shorten`（`https://example.com/very/long/path`）→ `ucpJ5q7`
  - `GET /ucpJ5q7` → `HTTP/1.0 302 Found`、`Location: https://example.com/very/long/path`
  - `https://example.com/パス?q=あ b` を短縮して `GET` → `Location: https://example.com/%E3%83%91%E3%82%B9?q=%E3%81%82%20b`
  - `$'https://example.com/a\r\nSet-Cookie: x=1'` を `POST` → `400 Bad Request`、`Set-Cookie` は返らない
  - 5000 バイトの本文 → `413 Request Entity Too Large`
  - `ss -ltn` で、`127.0.0.1:18765` だけで待ち受けていることを確かめた
  - `urls.json` と `urls.json.lock` は、どちらも権限 `600`
