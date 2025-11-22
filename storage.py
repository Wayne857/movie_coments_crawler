import csv
import json
import os
from typing import Dict, Iterable, Optional, Set


class JsonlWriter:
    def __init__(self, path: str) -> None:
        self.path = path
        # 确保路径的目录部分存在，如果路径没有目录部分则使用当前目录
        dir_name = os.path.dirname(path)
        if dir_name:  # 如果有目录部分
            os.makedirs(dir_name, exist_ok=True)
        else:  # 如果没有目录部分，使用当前目录
            os.makedirs(".", exist_ok=True)
        self._fh = open(self.path, "a", encoding="utf-8")

    def write(self, obj: Dict) -> None:
        self._fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


def load_existing_ids(path: str) -> Set[str]:
    s: Set[str] = set()
    if not os.path.exists(path):
        return s
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                rid = str(obj.get("review_id")) if obj.get("review_id") is not None else None
                if rid:
                    s.add(rid)
            except Exception:
                continue
    return s


def write_csv(path: str, rows: Iterable[Dict[str, Optional[str]]], fieldnames: Iterable[str]) -> None:
    # 确保路径的目录部分存在，如果路径没有目录部分则使用当前目录
    dir_name = os.path.dirname(path)
    if dir_name:  # 如果有目录部分
        os.makedirs(dir_name, exist_ok=True)
    else:  # 如果没有目录部分，使用当前目录
        os.makedirs(".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)