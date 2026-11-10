"""models.py 的单元测试。

这一组测试只测 Dish 这一个类：不读写文件、不碰终端，纯内存操作。
覆盖重点：默认值、类型转换、边界值、非法输入。
"""

import unittest

from models import Dish


def make_dish(**overrides) -> Dish:
    """测试辅助：先给一个「合法样本」，再用 overrides 改个别字段。"""
    data = dict(
        id=1,
        name="麻婆豆腐",
        category="川菜",
        price=28.0,
        spicy=2,
        rating=4.8,
        available=True,
        tags=["下饭"],
        desc="麻辣",
    )
    data.update(overrides)
    return Dish(**data)


class TestDishValid(unittest.TestCase):
    """合法输入应该被正常接受，并按规则整理。"""

    def test_正常创建(self):
        dish = make_dish()
        self.assertEqual(dish.id, 1)
        self.assertEqual(dish.name, "麻婆豆腐")
        self.assertEqual(dish.price, 28.0)

    def test_可选字段有默认值(self):
        dish = Dish(1, "白切鸡", "粤菜", 48)
        self.assertEqual(dish.spicy, 0)
        self.assertEqual(dish.rating, 5.0)
        self.assertTrue(dish.available)
        self.assertEqual(dish.tags, [])
        self.assertEqual(dish.desc, "")

    def test_菜名和分类会自动去首尾空格(self):
        dish = make_dish(name="  麻婆豆腐  ", category=" 川菜 ")
        self.assertEqual(dish.name, "麻婆豆腐")
        self.assertEqual(dish.category, "川菜")

    def test_价格四舍五入到分(self):
        self.assertEqual(make_dish(price=28.456).price, 28.46)

    def test_评分四舍五入到一位小数(self):
        self.assertEqual(make_dish(rating=4.84).rating, 4.8)

    def test_标签会去掉空串和空格(self):
        dish = make_dish(tags=[" 下饭 ", "", "招牌", "   "])
        self.assertEqual(dish.tags, ["下饭", "招牌"])

    def test_to_dict_与_from_dict_往返一致(self):
        dish = make_dish()
        restored = Dish.from_dict(dish.to_dict())
        self.assertEqual(dish, restored)  # dataclass 自动生成了 __eq__

    def test_from_dict_缺少可选字段时用默认值(self):
        dish = Dish.from_dict({"id": 7, "name": "酸梅汤", "category": "饮品", "price": 8})
        self.assertEqual(dish.spicy, 0)
        self.assertEqual(dish.rating, 5.0)
        self.assertTrue(dish.available)


class TestDishInvalid(unittest.TestCase):
    """非法输入必须抛 ValueError —— 这是「Data Class Validation」的核心。"""

    def test_各种非法输入都会抛异常(self):
        cases = {
            "空菜名": dict(name=""),
            "纯空格菜名": dict(name="   "),
            "价格为零": dict(price=0),
            "负价格": dict(price=-5),
            "价格是字符串": dict(price="28"),
            "价格是布尔": dict(price=True),
            "辣度为负": dict(spicy=-1),
            "辣度超过上限": dict(spicy=4),
            "评分过低": dict(rating=0.9),
            "评分过高": dict(rating=5.1),
            "id 为零": dict(id=0),
            "id 为负数": dict(id=-1),
            "id 是小数": dict(id=1.5),
            "标签不是列表": dict(tags="下饭"),
            "分类为空": dict(category=""),
        }
        for label, overrides in cases.items():
            with self.subTest(label=label):
                with self.assertRaises(ValueError):
                    make_dish(**overrides)

    def test_from_dict_缺少必填字段会抛_KeyError(self):
        with self.assertRaises(KeyError):
            Dish.from_dict({"name": "没有 id"})


if __name__ == "__main__":
    unittest.main()
