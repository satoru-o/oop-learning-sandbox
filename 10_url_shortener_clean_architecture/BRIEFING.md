# 10 打ち合わせ（短縮URL・クリーンアーキテクチャ）

<!-- 10章は途中（T3 まで済）からこのひな形を使い始めた。1〜3節は、その時点のコードを見て書いた。 -->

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
| 入口 | CLI の `shorten <URL>`（T9） | CLI の `resolve <コード>`（T9） |
| ユースケース | `ShortenUrl.execute(url)`（済） | `ResolveUrl.execute(code)`（T4） |
| domain | `Url` で URL を検査（T6 でつなぐ） | （なし） |
| 部品 | `CodeGenerator.generate()`（済）、`UrlRepository.save(code, url)`（済） | `UrlRepository.find(code)`（済） |
| 出力 | コードを表示（T9） | URL を表示。なければエラー表示（T5・T9） |

## 3. Walking Skeleton

10章ではやっていない。内側の部品から作り始めたので、入口から出力までは T9 の CLI で初めてつながる。

- 通す操作：shorten と resolve
- 流れ：CLI → `ShortenUrl` / `ResolveUrl` → `InMemoryUrlRepository` → CLI が表示
- 確かめるテスト：T9 で書く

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
