---
title: JSON ファイルを読み書きする（open のモード・with・json.dump / json.load・tmp_path）
date: 2026-12-05
topic: python
summary: "open(パス, モード, encoding=\"utf-8\") でファイルを開き、with を抜けると自動で閉じる。\"r\" は読む、\"w\" は開いた瞬間に中身を空にして書く、\"x\" はないときだけ作る。json.dump / json.load はファイル、json.dumps / json.loads は文字列を相手にする。空のファイルは JSON ではないので json.load が JSONDecodeError を投げる。dict をそのまま for で回すとキーだけが出る。ないキーを [] で引くと KeyError、.get なら None。pytest の tmp_path はテストごとの空ディレクトリ"
related:
  - src/shortener/adapters.py
  - tests/test_adapters_ca.py
  - adr/0012-json-file-repository-path-from-env-and-read-each-call.md
  - adr/0013-atomic-write-with-tmp-file-and-os-replace.md
  - notes/json-file-holes.md
---

# JSON ファイルを読み書きする（`open` のモード・`with`・`json.dump` / `json.load`・`tmp_path`）

T10 で、JSON ファイルに「コード → URL」を覚える `JsonFileUrlRepository` を作った。
ユーザーは、ファイルの読み書きに何を使うのかのイメージがつかめなかった。
Claude が道具を1つずつ説明し、ユーザーが `__init__` / `save` / `find` / `find_code` の骨組みを書いた。
そのあと、5件のテストが落ちた。
道具と、落ちた原因をまとめておく。

## 1. ファイルを開く：`open` と `with`

```python
with open("memo.json", "w", encoding="utf-8") as f:
    f.write("こんにちは")
```

- `open(パス, モード, encoding=...)` がファイルを開き、ファイルオブジェクト `f` を返す
- `with` を抜けると、Python が `f` を自動で閉じる。途中で例外が出ても閉じる
- `encoding="utf-8"` を書かないと、OS の既定の文字コードが使われる。Windows では日本語が化けることがある

モードは主に3つある。

| モード | 何をするか | ファイルがないとき |
| --- | --- | --- |
| `"r"` | 読む | `FileNotFoundError` |
| `"w"` | 書く。開いた瞬間に中身を空にする | 新しく作る |
| `"x"` | 書く | 新しく作る。すでにあれば `FileExistsError` |

`"w"` が開いた瞬間に中身を空にすることが、原子的な書き込みの話（`notes/json-file-holes.md` の1節）につながる。

## 2. JSON にする・JSON から戻す：`json.dump` と `json.load`

```python
import json

settings = {"theme": "dark", "lang": "ja"}

with open("settings.json", "w", encoding="utf-8") as f:
    json.dump(settings, f)          # dict を JSON の文字列にして f に書く

with open("settings.json", "r", encoding="utf-8") as f:
    loaded = json.load(f)           # f から読んで dict に戻す

print(loaded["theme"])              # dark
```

- `json.dump(オブジェクト, f)` は、`dict` などを JSON にしてファイルに書く
- `json.load(f)` は、ファイルの JSON を読んで `dict` などに戻す
- 名前に `s` が付いた `json.dumps` / `json.loads` は、ファイルではなく文字列を相手にする

`json.dump` は、日本語を既定で `\uXXXX` の形にして書く。
`ensure_ascii=False` を渡すと、日本語のまま書く。

```python
json.dumps({"a": "https://例え.jp/パス"})
# {"a": "https://例え.jp/パス"}

json.dumps({"a": "https://例え.jp/パス"}, ensure_ascii=False)
# {"a": "https://例え.jp/パス"}
```

`JsonFileUrlRepository` は既定の形のままにした。
どちらで書いても、`json.load` で読めば同じ文字列に戻る。

### 空のファイルは JSON ではない

中身が空のファイルを `json.load` すると、次のエラーになる。

```
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
```

そのため、`JsonFileUrlRepository.__init__` でファイルを作るときは、中身を空の `dict` を表す `{}` にした。

## 3. Green で落ちた5件の原因

ユーザーが書いた最初の形は次のとおりだった。

```python
class JsonFileUrlRepository:
    def __init__(self, path: str):
        self._path = path

    def save(self, code: str, url: str) -> None:
        data = self._create_tmp_table()
        data[code] = url
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def find(self, code: str) -> str | None:
        with open(self._path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        return loaded[code]

    def find_code(self, url: str) -> str | None:
        with open(self._path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        for saved_code, saved_url in loaded:
            if url == saved_url:
                return saved_code
        return None

    def _create_tmp_table(self) -> dict:
        data = {}
        return data
```

### 3.1 `__init__` でファイルを作っていない

`ShortenUrl.execute` は、最初に `find_code` を呼ぶ。
ファイルがまだないので、`"r"` で開いたところで落ちた。

```
E       FileNotFoundError: [Errno 2] No such file or directory: '/tmp/pytest-of-vscode/pytest-23/test_JSONファイルの保存先で短縮したコードで別のプロ0/urls.json'
```

5件のうち4件がこの原因だった。

### 3.2 `save` が前の中身を読まずに始めている

`_create_tmp_table()` は、いつも空の `{}` を返す。
`save` はそこに1件足して書くので、`save` のたびに前に書き留めた分が消える。
前の中身を読んでから1件足す形にした。

### 3.3 `find` が `loaded[code]` で引いている

`dict` にないキーを `[]` で引くと、`None` ではなく `KeyError` になる。

```python
loaded = {"abc123": "https://example.com/very/long/path"}
loaded["nothing"]       # KeyError: 'nothing'
loaded.get("nothing")   # None
```

`InMemoryUrlRepository.find` と同じく、`.get(code)` にした。

### 3.4 `find_code` が `dict` をそのまま `for` で回している

`dict` をそのまま `for` で回すと、キーだけが1つずつ出てくる。

```python
for k in loaded:
    print(k)            # abc123
```

`for saved_code, saved_url in loaded:` と書くと、キーの文字列 `"abc123"` を2つの変数に分けようとする。
`"abc123"` は6文字なので、次のエラーになる。

```
ValueError: too many values to unpack (expected 2)
```

キーと値の組を取り出すには `.items()` を使う。
`InMemoryUrlRepository.find_code` も `self._table.items()` で回している。

### 3.5 `"w"` で本物のファイルを直接開いている

`"w"` は開いた瞬間に中身を空にする。
`json.dump` が途中で失敗すると、半分だけ書かれたファイルが残る。
`.tmp` に書いてから `os.replace` で付け替える `_write` にした（`notes/json-file-holes.md` の1節、ADR 0013）。

## 4. 直したあとの形

```python
class JsonFileUrlRepository:
    def __init__(self, path: str):
        self._path = path
        if not os.path.exists(self._path):
            self._write({})

    def save(self, code: str, url: str) -> None:
        data = self._load()
        data[code] = url
        self._write(data)

    def find(self, code: str) -> str | None:
        return self._load().get(code)

    def find_code(self, url: str) -> str | None:
        for saved_code, saved_url in self._load().items():
            if url == saved_url:
                return saved_code
        return None

    def _load(self) -> dict[str, str]:
        with open(self._path, encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data: dict[str, str]) -> None:
        # 別のファイルに書き終えてから名前を付け替え、半分だけ書かれたファイルを残さない
        tmp_path = self._path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_path, self._path)
```

- `find` と `find_code` にあった同じ3行（開いて `json.load`）を、`_load` にまとめた。`save` も `_load` を使う
- `__init__` と `save` は、どちらも `_write` で書く
- `_load` の `open` にはモードを書かない。`open` の既定のモードは `"r"` なので、書くと ruff が UP015（Unnecessary mode argument）を出す

## 5. テストでファイルを作る場所：`tmp_path`

テストの引数に `tmp_path` と書くと、pytest がテストごとに新しい空のディレクトリを作り、その `pathlib.Path` を渡してくれる。

```python
def test_JSONファイルの保存先は書き留めたコードでURLを取り出せる(tmp_path):
    repository = JsonFileUrlRepository(path=str(tmp_path / "urls.json"))
```

- `tmp_path / "urls.json"` は、`pathlib.Path` の `/` でパスをつなげる書き方
- `JsonFileUrlRepository` は `path` を `str` で受け取るので、`str(...)` で変換して渡す
- テストごとに別のディレクトリなので、テスト同士が同じファイルを取り合わない
- 3.1 のエラーに出ている `/tmp/pytest-of-vscode/pytest-23/test_JSONファイルの保存先で短縮したコードで別のプロ0/` が、pytest が作ったディレクトリである
