"""report.py 的单元测试。

只测纯函数 build_html（拼字符串），外加一次真正写文件。
不需要浏览器、不需要服务器 —— 这也是把「生成内容」和「写文件」分开的好处。
"""

import shutil
import unittest
from pathlib import Path

import report
from models import Dish
from service import stats

BASE = Path(__file__).resolve().parent / "_tmp"


def make_dishes() -> list[Dish]:
    return [
        Dish(1, "麻婆豆腐", "川菜", 28, 2, 4.8, True, ["下饭"], "麻辣"),
        Dish(2, "白切鸡", "粤菜", 48, 0, 4.5, True, ["清淡"], ""),
        Dish(3, "剁椒鱼头", "湘菜", 68, 3, 4.6, False, ["招牌"], "鲜辣"),
    ]


class TestBuildHtml(unittest.TestCase):
    def setUp(self):
        self.dishes = make_dishes()
        self.html = report.build_html(self.dishes, stats(self.dishes))

    def test_是一张完整网页(self):
        self.assertTrue(self.html.startswith("<!doctype html>"))
        self.assertIn("</html>", self.html)

    def test_包含菜名和统计数字(self):
        self.assertIn("麻婆豆腐", self.html)
        self.assertIn("3 dishes", self.html)
        self.assertIn("¥48.00", self.html)  # 三道菜的平均价

    def test_是中英双语(self):
        # 老师用英文看，页面主要文案要有英文
        self.assertIn("Food Manager Report", self.html)
        self.assertIn("Dishes 菜品列表", self.html)
        self.assertIn("Available", self.html)

    def test_菜名里的尖括号会被转义(self):
        # 不转义的话，菜名叫 <script> 就能往页面里注入代码
        dish = Dish(9, "<script>", "其他", 1)
        html = report.build_html([dish], stats([dish]))
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

    def test_空数据也能生成(self):
        html = report.build_html([], stats([]))
        self.assertIn("0 dishes", html)


class TestWriteHtml(unittest.TestCase):
    def setUp(self):
        if BASE.exists():
            shutil.rmtree(BASE)
        BASE.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(BASE, ignore_errors=True)

    def test_写出文件并自动建目录(self):
        path = BASE / "out" / "report.html"
        report.write_html(make_dishes(), stats(make_dishes()), path)
        self.assertTrue(path.exists())
        self.assertIn("麻婆豆腐", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
