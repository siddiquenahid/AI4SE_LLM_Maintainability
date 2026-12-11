from typing import Any, Hashable, Optional

class KeyValueCache:
    def __init__(self) -> None:
        self.primary_cache = {}
        self.secondary_key_map = {}

    def put(self, primary_key: Hashable, value: Any, secondary_keys: Optional[list[Hashable]] = None) -> None:
        self.primary_cache[primary_key] = value
        if secondary_keys:
            for v1 in secondary_keys:
                self.secondary_key_map[v1] = primary_key

    def get_by_primary(self, primary_key: Hashable) -> Any:
        return self.primary_cache.get(primary_key, None)

    def get_by_secondary(self, secondary_key: Hashable) -> Any:
        v2 = self.secondary_key_map.get(secondary_key, None)
        return self.get_by_primary(v2) if v2 else None

    def delete(self, primary_key: Hashable) -> None:
        if primary_key in self.primary_cache:
            del self.primary_cache[primary_key]
            v3 = [k for k, v in self.secondary_key_map.items() if v == primary_key]
            for v4 in v3:
                del self.secondary_key_map[v4]