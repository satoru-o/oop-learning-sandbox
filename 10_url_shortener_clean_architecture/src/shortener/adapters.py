class InMemoryUrlRepository:
    def __init__(self):
        self._table = {}

    def save(self, code: str, url: str) -> None:
        self._table[code] = url

    def find(self, code: str) -> str | None:
        return self._table.get(code)

    def find_code(self, url: str) -> str | None:
        for saved_code, saved_url in self._table.items():
            if url == saved_url:
                return saved_code
        return None
