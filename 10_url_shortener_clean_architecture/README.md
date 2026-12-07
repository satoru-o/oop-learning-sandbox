# 10_url_shortener_clean_architecture: 短縮URL（クリーンアーキテクチャ）

## 🎯 この章のねらい
お題は小さくして、**層の分け方と依存の向き**の練習に集中します。お題は「短縮URL」です。05と同じく**テストを先に書き**、Red → Green → Refactor の小さな歩幅で層を育てます。

- 言語は **Python**、テストは **pytest**
- 標準ライブラリだけを使う
- 層（domain / usecases / adapters / main）に分け、依存は**内側へだけ**向ける
- 外側（保存先・コード生成・入口）を差し替えても、内側のコードが変わらないことを確かめる

---

## 📖 要求

| # | 要求 |
| --- | --- |
| 1 | 長いURLを渡すと、短いコードを返す |
| 2 | コードを渡すと、元のURLを返す |
| 3 | 同じURLを2回短縮したら、同じコードを返す |
| 4 | 不正なURL（http/https 以外など）は受け付けない |
| 5 | ✅【発展】入口を CLI に加えて HTTP（`http.server`）でも使える |

> 要求は進めながら増減してOKです。決めたことは `DESIGN.md` に反映します。

---

## 🧭 設計の考えどころ（答えは書きません）

1. **依存の向き**: `domain` は何を import してよい？ `usecases` は具象の保存先を知ってよい？
2. **URL の妥当性検査**: ドメインのルール？ ユースケースの仕事？ 入口の仕事？
3. **インターフェースの置き場所**: `UrlRepository` や `CodeGenerator` の `Protocol` は、どの層のファイルに置く？
4. **ユースケースの入出力**: 専用のデータ型にする？ ドメインのオブジェクトをそのまま返す？
5. **エラーの変換**: 「存在しないコード」「不正なURL」を、CLI のメッセージや終了コードに変えるのはだれ？
6. **組み立て役**: 具象クラスを知っている場所を、1か所だけにできる？
7. **テストのしやすさ**: ユースケースを、ファイルも CLI もなしでテストできる？
8. **TDDの歩幅**: 最初のテストは内側（domain）から？ 外側（CLI）から？ 層は**テストが分けたがったとき**に分ける

---

## ✅ 完成の目安

- [x] 要求1〜4がテストで守られている
- [x] `domain` / `usecases` が `adapters` を import していない
- [x] 保存先をメモリ → JSONファイルに替えても、`usecases` のコードは変わらない
- [x] CLI で `shorten <url>` / `resolve <code>` が動く
- [x] 【発展】HTTP で `POST /shorten` / `GET /<code>` が動く

## 📁 構成（叩き台。進めながら変えてOK）

```
10_url_shortener_clean_architecture/
├── adr/             # 設計判断の記録（1件1ファイル）
├── notes/           # わかりにくかったことのメモ
├── src/
│   └── shortener/   # domain / usecases / adapters / cli / main
└── tests/           # test_*_ca.py
```

> 09の `domain.py` などとぶつからないよう、モジュールは `shortener` パッケージの下に置き、テストファイル名には `_ca` を付けます。

## 🚀 実行方法

テストは、リポジトリの一番上で打ちます。

```bash
uv run pytest 10_url_shortener_clean_architecture
```

CLI も、リポジトリの一番上で起動します。ソルトは環境変数 `SHORTENER_SALT` で、保存先の JSON ファイルのパスは環境変数 `SHORTENER_DATA_FILE` で渡します。

毎回打たなくて済むように、環境変数は `10_url_shortener_clean_architecture/.env` に書いておきます。

```bash
# 10_url_shortener_clean_architecture/.env
SHORTENER_SALT=<自分で決めたソルト>
SHORTENER_DATA_FILE=${HOME}/.local/share/shortener/urls.json
PYTHONPATH=10_url_shortener_clean_architecture/src
```

`uv run --env-file` が `.env` を読み、書いてある環境変数を足してから Python を起動します。

```bash
uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main shorten https://example.com/very/long/path
uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.main resolve <コード>
```

- `.env` は `.gitignore` に入っています。ソルトを知られると、`urls.json` を書き換えた人が、合うコードを自分で計算できてしまうためです
- 作ったら `chmod 600 10_url_shortener_clean_architecture/.env` で、持ち主だけが読める権限にします
- `.env` の中では `${HOME}` は展開されますが、`~` は展開されません
- ソルトを替えると、前に作ったコードは `resolve` で「保存先の URL が書き換えられています」になります。`resolve` のときに、ソルトで URL からコードを計算し直して確かめているためです。ソルトを替えるときは、`urls.json` を消して作り直します
- 同じ名前の環境変数をコマンドの先頭でも渡すと、そちらが使われます（例：`SHORTENER_DATA_FILE=/tmp/urls.json uv run --env-file ...`）

- うまくいったら、結果を標準出力に出して、終了コード 0 で終わります
- 不正な URL や保存先にないコード、壊れていて読めない保存先のファイルなら、メッセージを標準エラー出力に出して、終了コード 1 で終わります
- `SHORTENER_SALT` か `SHORTENER_DATA_FILE` が設定されていないか空なら、メッセージを標準エラー出力に出して、終了コード 1 で終わります
- `SHORTENER_DATA_FILE` のファイルがなければ作ります。ディレクトリもなければ、持ち主だけが読み書きできる権限（`700`）で作ります
- ファイルは `src` の中に置かないでください。git で管理しているので、データがコミットに混ざります

HTTP の入口も、リポジトリの一番上で起動します。`127.0.0.1` だけで待ち受けるので、同じマシンの外からは使えません。ポートは環境変数 `SHORTENER_PORT` で渡します（なければ `8000`）。

```bash
uv run --env-file 10_url_shortener_clean_architecture/.env python -m shortener.serve
```

別のシェルから打ちます。

```bash
curl -X POST --data-binary 'https://example.com/very/long/path' http://127.0.0.1:8000/shorten
curl -i http://127.0.0.1:8000/<コード>
```

| 操作 | うまくいったとき | 失敗したとき |
| --- | --- | --- |
| `POST /shorten`（本文に URL） | `201`、本文にコード | 不正な URL・UTF-8 でない本文は `400`、`Content-Length` がないと `411`、4096 バイトを超えると `413`、コードがぶつかると `409`、保存先を読めないと `500` |
| `GET /<コード>` | `302`、`Location` に元の URL | 見つからないと `404`、書き換えられているか保存先を読めないと `500` |
