from collections import OrderedDict
from copy import deepcopy
from threading import Lock
from time import monotonic


class ObservationCache:
    def __init__(self, ttl, stale_limit, capacity=128):
        self.ttl = ttl
        self.stale_limit = stale_limit
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            entry = self.entries.get(key)
            if entry is None:
                return None, None
            stored_at, data = entry
            age = monotonic() - stored_at
            if age >= self.stale_limit:
                del self.entries[key]
                return None, None
            self.entries.move_to_end(key)
            return deepcopy(data), "fresh" if age < self.ttl else "stale"

    def put(self, key, data):
        with self.lock:
            self.entries[key] = (monotonic(), deepcopy(data))
            self.entries.move_to_end(key)
            if len(self.entries) > self.capacity:
                self.entries.popitem(last=False)

    def discard(self, key):
        with self.lock:
            self.entries.pop(key, None)
