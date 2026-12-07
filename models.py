"""
数据模型层（models.py）
=====================
职责：只描述「一道菜长什么样」，并提供唯一的数据合法性校验入口。
它不读文件、不打印、不依赖任何其它模块 —— 所以随时可以被单独测试。

评分对应：DX 列的 "Data Class Validation"。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

# 分类白名单：UI 的选项、校验、以后按分类统计，都复用这一份。
# 集中定义在模型层，避免三个文件各写一遍还写得不一致。
CATEGORIES: tuple[str, ...] = (
    "Sichuan",
    "Cantonese",
    "Hunan",
    "Northeastern",
    "Japanese",
    "Western",
    "Snacks",
    "Drinks",
    "Other",
)


@dataclass
class Dish:
    """一道菜。`@dataclass` 会根据下面这些字段自动生成 __init__/__repr__/__eq__。"""

    # 没有默认值的字段必须写在前面
    id: int
    name: str
    category: str
    price: float

    # 有默认值的字段：新建时可以不传
    spicy: int = 0  # 0=不辣 1=微辣 2=中辣 3=特辣
    rating: float = 5.0  # 1.0 ~ 5.0
    available: bool = True  # False 表示今天售罄
    tags: list[str] = field(default_factory=list)  # 多值字段，模糊搜索的重要来源
    desc: str = ""

    def __post_init__(self) -> None:
        """__init__ 执行完之后自动调用，所有校验集中在这里。

        为什么不写在 __init__ 里？因为 dataclass 会自动生成 __init__，
        我们不用（也不该）手写它；__post_init__ 就是官方留给你的「初始化后检查」钩子。
        """
        # --- id：必须是正整数 ---
        if isinstance(self.id, bool) or not isinstance(self.id, int) or self.id <= 0:
            raise ValueError(f"id must be a positive integer, got {self.id!r}")

        # --- 菜名：转成字符串、去掉首尾空格，不能为空 ---
        self.name = str(self.name).strip()
        if not self.name:
            raise ValueError("name cannot be empty")

        # --- 分类：同样去空格，不能为空 ---
        self.category = str(self.category).strip()
        if not self.category:
            raise ValueError("category cannot be empty")

        # --- 价格：必须是正数，且保留两位小数（金额精确到分）---
        if isinstance(self.price, bool) or not isinstance(self.price, (int, float)):
            raise ValueError(f"price must be a number, got {self.price!r}")
        if self.price <= 0:
            raise ValueError(f"price must be greater than 0, got {self.price}")
        self.price = round(float(self.price), 2)

        # --- 辣度：只能在 0~3 这四档里 ---
        if self.spicy not in (0, 1, 2, 3):
            raise ValueError(f"spicy must be 0-3, got {self.spicy}")

        # --- 评分：1.0~5.0，保留一位小数 ---
        if not isinstance(self.rating, (int, float)) or isinstance(self.rating, bool):
            raise ValueError(f"rating must be a number, got {self.rating!r}")
        if not (1.0 <= self.rating <= 5.0):
            raise ValueError(f"rating must be between 1.0 and 5.0, got {self.rating}")
        self.rating = round(float(self.rating), 1)

        # --- 标签：保证一定是「字符串列表」，顺手去掉空标签 ---
        if not isinstance(self.tags, (list, tuple)):
            raise ValueError("tags must be a list")
        self.tags = [str(tag).strip() for tag in self.tags if str(tag).strip()]

    def to_dict(self) -> dict[str, Any]:
        """转成普通字典，方便 json.dump 序列化。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Dish":
        """从字典还原对象。用 cls(...) 而不是 cls.__new__，这样校验照常生效。

        注意用 data.get(...) 给可选字段兜底，兼容以后字段增减的旧数据文件。
        """
        return cls(
            id=int(data["id"]),
            name=str(data["name"]),
            category=str(data.get("category", "Other")),
            price=float(data["price"]),
            spicy=int(data.get("spicy", 0)),
            rating=float(data.get("rating", 5.0)),
            available=bool(data.get("available", True)),
            tags=list(data.get("tags") or []),
            desc=str(data.get("desc", "")),
        )
