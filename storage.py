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
    {"id": 1, "name": "麻婆豆腐", "category": "川菜", "price": 28, "spicy": 2,
     "rating": 4.8, "available": True, "tags": ["下饭", "招牌", "tofu"], "desc": "嫩豆腐配牛肉末，麻辣鲜香"},
    {"id": 2, "name": "宫保鸡丁", "category": "川菜", "price": 32, "spicy": 2,
     "rating": 4.6, "available": True, "tags": ["下饭", "经典", "chicken"], "desc": "鸡丁、花生米、干辣椒爆炒"},
    {"id": 3, "name": "回锅肉", "category": "川菜", "price": 36, "spicy": 2,
     "rating": 4.7, "available": True, "tags": ["下饭"], "desc": "五花肉配蒜苗，肥而不腻"},
    {"id": 4, "name": "白切鸡", "category": "粤菜", "price": 48, "spicy": 0,
     "rating": 4.5, "available": True, "tags": ["清淡", "chicken"], "desc": "皮爽肉滑，配姜葱蘸料"},
    {"id": 5, "name": "虾饺", "category": "粤菜", "price": 22, "spicy": 0,
     "rating": 4.9, "available": True, "tags": ["点心", "招牌"], "desc": "晶莹薄皮包鲜虾"},
    {"id": 6, "name": "剁椒鱼头", "category": "湘菜", "price": 68, "spicy": 3,
     "rating": 4.6, "available": True, "tags": ["招牌"], "desc": "胖头鱼配剁椒蒸制，鲜辣"},
    {"id": 7, "name": "小炒黄牛肉", "category": "湘菜", "price": 58, "spicy": 3,
     "rating": 4.4, "available": False, "tags": ["下饭"], "desc": "黄牛肉和小米辣猛火快炒"},
    {"id": 8, "name": "锅包肉", "category": "东北菜", "price": 38, "spicy": 0,
     "rating": 4.3, "available": True, "tags": ["酸甜"], "desc": "外酥里嫩，酸甜口"},
    {"id": 9, "name": "三文鱼刺身", "category": "日料", "price": 88, "spicy": 0,
     "rating": 4.7, "available": True, "tags": ["生食", "高档"], "desc": "厚切挪威三文鱼"},
    {"id": 10, "name": "提拉米苏", "category": "西餐", "price": 26, "spicy": 0,
     "rating": 4.8, "available": True, "tags": ["甜品"], "desc": "马斯卡彭奶酪配咖啡酒"},
    {"id": 11, "name": "酸梅汤", "category": "饮品", "price": 8, "spicy": 0,
     "rating": 4.2, "available": True, "tags": ["解辣", "drink"], "desc": "冰镇乌梅山楂熬煮"},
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
        print(f"[警告] 数据文件损坏（{exc}），已备份为 {backup.name}，使用初始数据重建。")
        dishes = _seed()
        save_dishes(dishes, path)
        return dishes

    # 情况 3：JSON 合法，但最外层不是数组（比如被改成了单个对象）
    if not isinstance(raw, list):
        print("[警告] 数据文件最外层应为数组，使用初始数据重建。")
        dishes = _seed()
        save_dishes(dishes, path)
        return dishes

    # 情况 4：逐条解析；一条坏数据只跳过一条，不影响整个文件
    dishes: list[Dish] = []
    for index, item in enumerate(raw, start=1):
        try:
            dishes.append(Dish.from_dict(item))
        except (KeyError, TypeError, ValueError) as exc:
            print(f"[警告] 第 {index} 条数据无法解析，已跳过：{exc}")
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
        writer.writerow(["id", "菜名", "分类", "价格", "辣度", "评分", "在售", "标签", "简介"])
        for dish in dishes:
            writer.writerow([
                dish.id,
                dish.name,
                dish.category,
                f"{dish.price:.2f}",
                dish.spicy,
                dish.rating,
                "是" if dish.available else "否",
                "|".join(dish.tags),
                dish.desc,
            ])
    return path
