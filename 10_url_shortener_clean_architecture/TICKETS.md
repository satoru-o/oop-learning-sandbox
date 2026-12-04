# チケット

1チケットにつき、Red → Green →（Refactor）→ コミットを1回やります。
後ろのほうのチケットは、進めながら割ったり足したりします。

| # | チケット | 層 | 種類 | 状態 |
| --- | --- | --- | --- | --- |
| T0 | 登場人物と依存の向きの地図を `DESIGN.md` に書く | all | 設計 | 済 |
| T1 | `InMemoryUrlRepository` に書き留めたコードで、URL を取り出せる | adapters | テスト | 済 |
| T2 | `ShortenUrl` が、作ったコードと URL を保存先に書き留める | usecases | テスト | 済 |
| T3 | 保存先の約束ごと `UrlRepository`（Protocol）を usecases に置く | usecases | Refactor | 済 |
| T4 | `ResolveUrl` にコードを渡すと、元の URL を返す（要求2） | usecases | テスト | 済 |
| T5 | 存在しないコードを `ResolveUrl` に渡すとエラーになる | usecases | テスト | 済 |
| T6 | `ShortenUrl` に不正な URL を渡すとエラーになる（要求4） | usecases | テスト | 済 |
| T7 | 同じ URL を2回短縮すると、同じコードを返す（要求3） | usecases | テスト | 済 |
| T8 | 本物のコード生成器 `HashCodeGenerator`（固定ソルトの HMAC）を作る | adapters | テスト | 済 |
| T9a | `Cli` の `run` で `shorten` / `resolve` が動く | adapters | テスト | 済 |
| T9b | main の1か所で組み立て、シェルから起動できる | main | 手で確認 | 済 |
| T9c | コードを英数字62文字で作り、`resolve` の引数がオプションと間違えられないようにする | adapters | テスト | 済 |
| T10 | 保存先を JSON ファイル版に替えても、usecases は変わらない | adapters | テスト | 未着手 |
| T11 | 【発展】HTTP の入口 | adapters | テスト | 未着手 |
| T12 | 【発展・やらなくてもよい】作ったコードが、違う URL ですでに使われていたら例外を投げる | usecases | テスト | 未着手 |
| T13 | 【発展】制御文字（ESC・改行など）の入った URL は受け付けない。`resolve` の出力が端末の命令や改行として読まれる穴、T11 の `Location` ヘッダーを切られる穴をふさぐ。検査する層は打ち合わせで決める | 未定 | テスト | 未着手 |

## 済んだもの（チケットを切る前）

- `Url` は http/https とホスト名を検査し、不変で中身で比べられる（要求4の domain 側）
- `ShortenUrl` に URL を渡すと、コード生成器が作ったコードを返す（要求1。まだ保存はしない）
