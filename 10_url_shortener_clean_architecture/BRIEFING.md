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
