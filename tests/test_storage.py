"""storage.py 的单元测试。

这一组必须动文件，所以每个测试用 tests/_tmp 下的独立目录，测完删掉。
（不用系统临时目录：Windows 上 %TEMP% 位置、权限都可能不同，出了 bug 难复现。）
"""

import contextlib
import io
import json
import shutil
import unittest
from pathlib import Path

import storage
from models import Dish

BASE = Path(__file__).resolve().parent / "_tmp"


def make_dishes() -> list[Dish]:
    return [
        Dish(1, "麻婆豆腐", "川菜", 28, 2, 4.8, True, ["下饭"], "麻辣"),
        Dish(2, "白切鸡", "粤菜", 48, 0, 4.5, True, ["清淡"], ""),
    ]


class TestStorage(unittest.TestCase):
    def setUp(self):
        # 每个测试开始前：清空并重建一个干净的临时目录
        if BASE.exists():
            shutil.rmtree(BASE)
        BASE.mkdir(parents=True)
        self.path = BASE / "data" / "dishes.json"

    def tearDown(self):
        # 每个测试结束后：删掉临时目录，不在项目里留垃圾
        shutil.rmtree(BASE, ignore_errors=True)

    # ---------- 正常路径 ----------

    def test_保存后能原样读回(self):
        storage.save_dishes(make_dishes(), self.path)
        loaded = storage.load_dishes(self.path)
        self.assertEqual(loaded, make_dishes())  # Dish 的 __eq__ 逐字段比较

    def test_中文原样写入不转义(self):
        storage.save_dishes(make_dishes(), self.path)
        raw_text = self.path.read_text(encoding="utf-8")
        self.assertIn("麻婆豆腐", raw_text)      # 而不是 \u9ebb\u5a46
        self.assertNotIn("\\u", raw_text)

    def test_保存会自动创建多层目录(self):
        deep_path = BASE / "a" / "b" / "c" / "dishes.json"
        storage.save_dishes(make_dishes(), deep_path)
        self.assertTrue(deep_path.exists())

    def test_保存是覆盖而不是追加(self):
        storage.save_dishes(make_dishes(), self.path)
        storage.save_dishes(make_dishes()[:1], self.path)
        self.assertEqual(len(storage.load_dishes(self.path)), 1)

    def test_保存完成后不留临时文件(self):
        storage.save_dishes(make_dishes(), self.path)
        leftovers = list(self.path.parent.iterdir())
        self.assertEqual([p.name for p in leftovers], ["dishes.json"])

    # ---------- 异常路径 ----------

    def test_文件不存在时自动生成种子数据并落盘(self):
        self.assertFalse(self.path.exists())
        loaded = storage.load_dishes(self.path)
        self.assertEqual(len(loaded), len(storage.SEED_DISHES))
        self.assertTrue(self.path.exists())

    def test_坏_JSON_会备份并重建(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ 这不是合法的 JSON", encoding="utf-8")

        # 加载时会打印警告，这里把它吞掉，让测试输出保持干净
        with contextlib.redirect_stdout(io.StringIO()):
            loaded = storage.load_dishes(self.path)

        self.assertEqual(len(loaded), len(storage.SEED_DISHES))
        backup = self.path.with_name(self.path.name + ".bak")
        self.assertTrue(backup.exists())
        self.assertEqual(backup.read_text(encoding="utf-8"), "{ 这不是合法的 JSON")

    def test_最外层不是数组时重建(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            loaded = storage.load_dishes(self.path)
        self.assertEqual(len(loaded), len(storage.SEED_DISHES))

    def test_单条坏数据只跳过那一条(self):
        good = {"id": 1, "name": "好菜", "category": "川菜", "price": 10}
        bad = {"id": 2, "name": "坏菜"}  # 缺 category/price
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps([good, bad], ensure_ascii=False), encoding="utf-8")

        with contextlib.redirect_stdout(io.StringIO()):
            loaded = storage.load_dishes(self.path)

        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].name, "好菜")

    # ---------- 导出 ----------

    def test_导出_CSV_表头和行数正确(self):
        csv_path = BASE / "out" / "dishes.csv"
        storage.export_csv(make_dishes(), csv_path)
        lines = csv_path.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines), 3)  # 1 行表头 + 2 行数据
        self.assertIn("name", lines[0])
        self.assertIn("麻婆豆腐", lines[1])

    def test_导出_CSV_带_BOM_防止_Excel_乱码(self):
        csv_path = BASE / "dishes.csv"
        storage.export_csv(make_dishes(), csv_path)
        self.assertTrue(csv_path.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_导出空列表也有表头(self):
        csv_path = BASE / "empty.csv"
        storage.export_csv([], csv_path)
        self.assertEqual(len(csv_path.read_text(encoding="utf-8-sig").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
