"""
数据持久化层（storage.py）
========================
职责：把内存里的 list[Dish] 存成 JSON 文件，或从 JSON 文件读回 list[Dish]。
不做任何业务判断（该不该删、怎么排序、怎么过滤，都不归它管）。

为什么选 JSON 而不是 CSV：
  1. 一道菜有 tags（列表）这种嵌套结构，CSV 的一个格子塞不下，读回来还要拆字符串；
  2. JSON 天然支持列表、布尔、数字，和 Python 的 dict/list 几乎一一对应；
  3. 标准库自带 json，不用装第三方库。
  CSV 更适合「导出给 Excel 看」，不适合当主存储。
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from models import Dish

# __file__ 是当前这个 .py 文件，.parent 是它所在目录。
# 用绝对路径，这样不管从哪个目录运行 main.py，都能找到数据文件。
DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_FILE = DATA_DIR / "dishes.json"

# 初始数据：第一次运行（没有数据文件）时写进去，免得程序打开是空的。
SEED_DISHES: list[dict] = [
    {"id": 1, "name": "Mapo Tofu", "category": "Sichuan", "price": 28, "spicy": 2,
     "rating": 4.8, "available": True, "tags": ["classic", "tofu"],
     "desc": "Silken tofu with minced beef in a spicy bean sauce"},
    {"id": 2, "name": "Kung Pao Chicken", "category": "Sichuan", "price": 32, "spicy": 2,
     "rating": 4.6, "available": True, "tags": ["classic", "chicken"],
     "desc": "Diced chicken, peanuts and dried chillies"},
    {"id": 3, "name": "Twice-Cooked Pork", "category": "Sichuan", "price": 36, "spicy": 2,
     "rating": 4.7, "available": True, "tags": ["classic"],
     "desc": "Pork belly with leeks and chilli bean paste"},
    {"id": 4, "name": "White Cut Chicken", "category": "Cantonese", "price": 48, "spicy": 0,
     "rating": 4.5, "available": True, "tags": ["light", "chicken"],
     "desc": "Poached chicken served with ginger scallion oil"},
    {"id": 5, "name": "Har Gow", "category": "Cantonese", "price": 22, "spicy": 0,
     "rating": 4.9, "available": True, "tags": ["dim sum", "classic"],
     "desc": "Steamed shrimp dumplings in a translucent wrapper"},
    {"id": 6, "name": "Chilli Fish Head", "category": "Hunan", "price": 68, "spicy": 3,
     "rating": 4.6, "available": True, "tags": ["classic"],
     "desc": "Bighead carp steamed under a blanket of chopped chilli"},
    {"id": 7, "name": "Beef with Chilli", "category": "Hunan", "price": 58, "spicy": 3,
     "rating": 4.4, "available": False, "tags": ["classic"],
     "desc": "Sliced beef flash-fried with bird eye chillies"},
    {"id": 8, "name": "Sweet & Sour Pork", "category": "Northeastern", "price": 38, "spicy": 0,
     "rating": 4.3, "available": True, "tags": ["sweet and sour"],
     "desc": "Crisp pork in a sweet and sour glaze"},
    {"id": 9, "name": "Salmon Sashimi", "category": "Japanese", "price": 88, "spicy": 0,
     "rating": 4.7, "available": True, "tags": ["raw", "premium"],
     "desc": "Thick slices of Norwegian salmon"},
    {"id": 10, "name": "Tiramisu", "category": "Western", "price": 26, "spicy": 0,
     "rating": 4.8, "available": True, "tags": ["dessert"],
     "desc": "Mascarpone cream and coffee soaked sponge"},
    {"id": 11, "name": "Sour Plum Drink", "category": "Drinks", "price": 8, "spicy": 0,
     "rating": 4.2, "available": True, "tags": ["refreshing", "drink"],
     "desc": "Chilled smoked plum and hawthorn infusion"},
]


def _seed() -> list[Dish]:
    """把种子数据转成 Dish 对象。走 from_dict 是为了顺便验证种子数据本身合法。"""
    return [Dish.from_dict(item) for item in SEED_DISHES]


def load_dishes(path: Path = DATA_FILE) -> list[Dish]:
    """读文件 → list[Dish]。

    一共要处理四种情况：
      1. 文件不存在 → 建种子数据并落盘
      2. 文件不是合法 JSON → 备份坏文件，重建
      3. 最外层不是数组 → 同样重建
      4. 单条数据坏了 → 跳过那一条，保住其余数据
    """
    path = Path(path)

    # 情况 1：文件不存在（第一次运行、或者被误删）
    if not path.exists():
        dishes = _seed()
        save_dishes(dishes, path)  # 顺手落盘，下次就有文件读了
        return dishes

    # 情况 2：文件存在但内容不是合法 JSON（手动改坏、或写到一半断电）
    try:
        with path.open("r", encoding="utf-8") as file:
            raw = json.load(file)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        backup = path.with_name(path.name + ".bak")
        path.replace(backup)  # 把坏文件改名保留，不直接删，方便事后排查
        print(f"[warn] data file is corrupt ({exc}); backed up as {backup.name}, rebuilding from seed data.")
        dishes = _seed()
        save_dishes(dishes, path)
        return dishes

    # 情况 3：JSON 合法，但最外层不是数组（比如被改成了单个对象）
    if not isinstance(raw, list):
        print("[warn] the data file must contain a JSON array; rebuilding from seed data.")
        dishes = _seed()
        save_dishes(dishes, path)
        return dishes

    # 情况 4：逐条解析；一条坏数据只跳过一条，不影响整个文件
    dishes: list[Dish] = []
    for index, item in enumerate(raw, start=1):
        try:
            dishes.append(Dish.from_dict(item))
        except (KeyError, TypeError, ValueError) as exc:
            print(f"[warn] record {index} cannot be parsed and was skipped: {exc}")
    return dishes


def save_dishes(dishes: list[Dish], path: Path = DATA_FILE) -> None:
    """list[Dish] → 文件（原子写入）。

    为什么不直接 open(path, "w") 往目标文件里写？
    因为写到一半程序崩了/断电，目标文件就变成半截的坏 JSON，所有数据一起丢。
    「原子写入」的做法是：
      1. 先写一个同目录下的临时文件；
      2. 写成功、并且刷到磁盘之后，再用 os.replace 一步替换目标文件。
    os.replace 在同一个磁盘上是原子操作，所以目标文件要么是旧的完整版，要么是新的完整版。
    """
    path = Path(path)

    # parents=True：data/ 目录不存在就自动建；exist_ok=True：已存在不报错
    path.parent.mkdir(parents=True, exist_ok=True)

    # 对象列表 → 字典列表（json 只认识 dict/list/str/int/float/bool/None）
    data = [dish.to_dict() for dish in dishes]

    # mkstemp 会在同目录下创建唯一名字的临时文件，返回 (文件描述符, 路径)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".dishes-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            # ensure_ascii=False：中文原样写入，不会变成 \u4e2d 这种转义
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())  # 强制把缓冲区数据刷到磁盘
        os.replace(tmp_name, path)  # 原子替换
    except BaseException:
        # 任何一步失败，都要把临时文件清掉，别在目录里留垃圾
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def export_csv(dishes: list[Dish], path: Path, *, encoding: str = "utf-8-sig") -> Path:
    """把菜品导出成 CSV，方便用 Excel 打开。

    为什么用 utf-8-sig？Excel 默认按本地编码读 CSV，带 BOM 的 UTF-8 才能正确
    显示中文，否则打开就是乱码。这是 CSV 导出最常见的坑。
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding=encoding) as file:
        writer = csv.writer(file)
        writer.writerow(["id", "name", "category", "price", "spicy", "rating", "available", "tags", "description"])
        for dish in dishes:
            writer.writerow([
                dish.id,
                dish.name,
                dish.category,
                f"{dish.price:.2f}",
                dish.spicy,
                dish.rating,
                "yes" if dish.available else "no",
                "|".join(dish.tags),
                dish.desc,
            ])
    return path
