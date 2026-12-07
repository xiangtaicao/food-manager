"""
界面层（ui.py）
=============
职责：和用户对话 —— 打印菜单、读取输入、把结果画成表格。
常规读写文件它不碰：保存动作由 main.py 把 storage.save_dishes 当作参数传进来
（「依赖注入」）。唯一例外是「导出 CSV / 网页报表」—— 那是用户当场要求的文件
输出，直接复用 storage.export_csv 和 report.write_html。

本文件包含三件事：
  1. 终端颜色与格式化（ANSI 转义序列 + 中文宽度对齐）
  2. 输入校验（ask_* 系列函数，输错循环重问，绝不让程序崩）
  3. 菜单循环与各功能流程
"""

from __future__ import annotations

import os
import sys
import unicodedata
from typing import Callable

import report
import service
import storage
from models import CATEGORIES, Dish

# 保存函数的长相：收一个菜品列表，返回 None
SaveFn = Callable[[list[Dish]], None]


# ============================================================
# 一、颜色
# ============================================================

class Color:
    """ANSI 转义序列。终端收到 ESC[...m 就会切换颜色/样式。

    注意：这些字符本身不占显示宽度，所以表格要「先按纯文本补空格，
    再套颜色」，顺序反了就会错位（下面 _style_cell 就是这么做的）。
    """
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"


def _enable_vt() -> None:
    """让 Windows 10 以前的旧控制台也认识 ANSI 转义。

    os.system("") 会打开一个空的 cmd，顺手触发控制台启用 VT 处理。
    这是 Windows 上最省事的一招；在 Windows Terminal / VS Code 里本来就行。
    """
    if os.name == "nt":
        try:
            os.system("")
        except Exception:
            pass


def _color_enabled() -> bool:
    """决定要不要输出颜色。三个条件：
    1. 用户显式设了 NO_COLOR（业界约定：设了就不要颜色）；
    2. 用户显式设了 FORCE_COLOR（演示、录屏时强制上色）；
    3. 输出被重定向到文件/管道时不要颜色（否则日志里全是乱码）。
    """
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


_enable_vt()
_ENABLED = _color_enabled()


def paint(text: str, *styles: str) -> str:
    """给一段文字套颜色。颜色关闭时原样返回，代码不用到处写判断。"""
    if not _ENABLED:
        return text
    return "".join(styles) + text + Color.RESET


# 统一的提示风格
def info(message: str) -> None:
    print(paint("  " + message, Color.CYAN))


def ok(message: str) -> None:
    print(paint("  √ " + message, Color.GREEN))


def warn(message: str) -> None:
    print(paint("  ! " + message, Color.YELLOW))


def error(message: str) -> None:
    print(paint("  × " + message, Color.RED))


# ============================================================
# 二、中文宽度对齐
# ============================================================

def _width(text: str) -> int:
    """字符串在终端里占几列：中文/全角字符占 2 列，英文数字占 1 列。

    len("川菜") 是 2，但它真实占 4 列；直接用 len() 补空格表格就会歪。
    """
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    """右侧补空格到指定显示宽度。max(0, ...) 防止文字超宽时算出负数。"""
    return text + " " * max(0, width - _width(text))


def _clip(text: str, width: int) -> str:
    """超宽就截断并加省略号，避免菜名太长把表格撑乱。"""
    if _width(text) <= width:
        return text
    result, used = "", 0
    for char in text:
        char_width = 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        if used + char_width > width - 1:  # 留 1 列给省略号
            break
        result += char
        used += char_width
    return result + "…"


# 列名和列宽（想加列只改这一处）
COLUMNS = [
    ("ID", 5),
    ("菜名", 18),
    ("分类", 8),
    ("价格", 9),
    ("辣度", 7),
    ("评分", 6),
    ("可售", 6),
]


def _style_cell(value: str, width: int, style: str = "") -> str:
    """先按纯文本截断+补空格，再套颜色 —— 顺序不能反。"""
    padded = _pad(_clip(value, width), width)
    return paint(padded, style) if style else padded


def show_table(dishes: list[Dish]) -> None:
    """把菜品列表画成彩色表格。"""
    if not dishes:
        info("（没有匹配的菜品）")
        return

    header = "".join(
        paint(_pad(title, width), Color.BOLD + Color.BLUE) for title, width in COLUMNS
    )
    print("  " + header)
    print("  " + paint("-" * _width(header), Color.DIM))  # 用纯文本量宽度再上色

    for dish in dishes:
        spicy_text = "不辣" if dish.spicy == 0 else "辣" * dish.spicy
        spicy_style = {0: "", 1: Color.GREEN, 2: Color.YELLOW, 3: Color.RED}[dish.spicy]

        cells = [
            _style_cell(str(dish.id), 5, Color.DIM),
            _style_cell(dish.name, 18),
            _style_cell(dish.category, 8, Color.MAGENTA),
            _style_cell(f"¥{dish.price:.2f}", 9, Color.CYAN),
            _style_cell(spicy_text, 7, spicy_style),
            _style_cell(f"{dish.rating:.1f}", 6,
                        Color.YELLOW if dish.rating >= 4.5 else ""),
            _style_cell("√" if dish.available else "×", 6,
                        Color.GREEN if dish.available else Color.RED),
        ]
        print("  " + "".join(cells))

    print(paint(f"  共 {len(dishes)} 道菜", Color.DIM))


def show_detail(dish: Dish) -> None:
    """显示一道菜的完整信息（编辑/删除前用来确认操作对象）。"""
    print(f"  ID: {dish.id} | 菜名: {paint(dish.name, Color.BOLD)} | "
          f"分类: {paint(dish.category, Color.MAGENTA)}")
    print(f"  价格: ¥{dish.price:.2f} | 辣度: {dish.spicy} | "
          f"评分: {dish.rating:.1f} | 可售: "
          + (paint("是", Color.GREEN) if dish.available else paint("否（售罄）", Color.RED)))
    print(f"  标签: {'、'.join(dish.tags) if dish.tags else '无'}")
    print(f"  简介: {dish.desc or '无'}")


# ============================================================
# 三、输入校验
# ============================================================
# 原则：所有来自用户的输入都不信任。
# int()/float() 遇到 "abc" 会抛 ValueError —— 我们捕获它、提示、再来一次，
# 而不是让异常一路冒到顶层把程序炸掉。

def ask_text(prompt: str, default: str = "") -> str:
    """读一行文字。直接回车就用默认值。"""
    raw = input(f"  {prompt}").strip()
    return raw if raw else default


def ask_int(prompt: str, minimum: int | None = None,
            maximum: int | None = None, default: int | None = None):
    """读整数，输错就循环重问。default 不为 None 时，空输入返回默认值。"""
    hint = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"  {prompt}{hint}: ").strip()
        if raw == "" and default is not None:
            return default
        try:
            value = int(raw)
        except ValueError:
            error("这不是整数，请重新输入。")
            continue
        if minimum is not None and value < minimum:
            error(f"不能小于 {minimum}，请重新输入。")
            continue
        if maximum is not None and value > maximum:
            error(f"不能大于 {maximum}，请重新输入。")
            continue
        return value


def ask_float(prompt: str, default: float | None = None,
              minimum: float | None = None) -> float | None:
    """读小数，同样输错重问；minimum 用来拦截 0 和负数。"""
    hint = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"  {prompt}{hint}: ").strip()
        if raw == "":
            return default
        try:
            value = float(raw)
        except ValueError:
            error("这不是数字，请重新输入。")
            continue
        if minimum is not None and value < minimum:
            error(f"必须 ≥ {minimum}，请重新输入。")
            continue
        return round(value, 2)


def ask_category(default: str = "") -> str:
    """选分类：可以输序号，也可以直接输名称（允许自定义分类）。"""
    print("  可选分类：" + " / ".join(f"{i}.{c}" for i, c in enumerate(CATEGORIES, 1)))
    raw = input("  分类（序号或名称，回车用默认）: ").strip()
    if not raw:
        return default
    if raw.isdigit():
        index = int(raw)
        if 1 <= index <= len(CATEGORIES):
            return CATEGORIES[index - 1]
        warn(f"序号超出范围，按自定义分类「{raw}」处理。")
    return raw


def ask_yes_no(prompt: str, default: bool = False) -> bool:
    """读 y/n。直接回车用默认值。"""
    hint = "[y/N]" if not default else "[Y/n]"
    while True:
        raw = input(f"  {prompt} {hint}: ").strip().lower()
        if raw == "":
            return default
        if raw in ("y", "yes", "是"):
            return True
        if raw in ("n", "no", "否"):
            return False
        error("请输入 y 或 n。")


# ============================================================
# 四、各个功能流程
# ============================================================
# 约定：每个 flow 都返回「最新的菜品列表」，交给 run() 继续用。

def add_flow(dishes: list[Dish], save: SaveFn) -> list[Dish]:
    print(paint("\n--- 添加菜品（回车跳过可选字段）---", Color.BOLD))
    name = ask_text("菜名: ")
    if not name:
        warn("菜名不能为空，已取消。")
        return dishes

    category = ask_category() or "其他"

    price = ask_float("价格（元）", minimum=0.01)
    if price is None:
        warn("价格不能为空，已取消。")
        return dishes

    spicy = ask_int("辣度（0 不辣 ~ 3 特辣）", minimum=0, maximum=3, default=0)
    rating = ask_float("评分（1~5）", default=5.0, minimum=1.0)
    available = ask_yes_no("今天可售？", default=True)

    raw_tags = ask_text("标签（多个用逗号分隔，可留空）: ")
    tags = [tag.strip() for tag in raw_tags.replace("，", ",").split(",") if tag.strip()]
    desc = ask_text("简介（可留空）: ")

    try:
        # 最后一道防线仍然是 Dish 的 __post_init__：
        # 界面层负责「把值收齐」，模型层负责「判断值合不合法」，各管一段。
        dish = Dish(
            id=service.next_id(dishes),
            name=name,
            category=category,
            price=price,
            spicy=spicy,
            rating=rating,
            available=available,
            tags=tags,
            desc=desc,
        )
    except ValueError as exc:
        error(f"创建失败：{exc}")
        return dishes

    updated = service.add_dish(dishes, dish)
    save(updated)
    ok(f"已添加 #{dish.id} {dish.name}")
    return updated


def edit_flow(dishes: list[Dish], save: SaveFn) -> list[Dish]:
    print(paint("\n--- 编辑菜品 ---", Color.BOLD))
    dish_id = ask_int("要编辑的菜品 ID: ", minimum=1)
    target = service.find_by_id(dishes, dish_id)
    if target is None:
        error(f"没有找到 ID 为 {dish_id} 的菜品。")
        return dishes

    show_detail(target)
    info("下面直接回车表示「保持原值」。")

    name = ask_text(f"菜名 [{target.name}]: ", target.name)
    category = ask_category(default=target.category)
    price = ask_float("价格（元）", default=target.price, minimum=0.01)
    spicy = ask_int("辣度（0~3）", minimum=0, maximum=3, default=target.spicy)
    rating = ask_float("评分（1~5）", default=target.rating, minimum=1.0)
    available = ask_yes_no("今天可售？", default=target.available)
    raw_tags = ask_text(f"标签 [{('、'.join(target.tags) or '无')}]: ")
    desc = ask_text(f"简介 [{target.desc or '无'}]: ", target.desc)

    tags = target.tags
    if raw_tags:
        tags = [tag.strip() for tag in raw_tags.replace("，", ",").split(",") if tag.strip()]

    try:
        updated_dish = Dish(
            id=target.id,  # id 不变，否则就成了「删一条再插一条」
            name=name,
            category=category,
            price=price if price is not None else target.price,
            spicy=spicy,
            rating=rating if rating is not None else target.rating,
            available=available,
            tags=tags,
            desc=desc,
        )
    except ValueError as exc:
        error(f"保存失败：{exc}")
        return dishes

    updated = service.update_dish(dishes, updated_dish)
    save(updated)
    ok(f"已更新 #{updated_dish.id} {updated_dish.name}")
    return updated


def delete_flow(dishes: list[Dish], save: SaveFn) -> list[Dish]:
    print(paint("\n--- 删除菜品 ---", Color.BOLD))
    dish_id = ask_int("要删除的菜品 ID: ", minimum=1)
    target = service.find_by_id(dishes, dish_id)
    if target is None:
        error(f"没有找到 ID 为 {dish_id} 的菜品。")
        return dishes

    show_detail(target)
    if not ask_yes_no("确认删除？", default=False):
        info("已取消。")
        return dishes

    updated = service.delete_dish(dishes, dish_id)
    save(updated)
    ok(f"已删除 #{dish_id} {target.name}")
    return updated


def search_flow(dishes: list[Dish]) -> None:
    print(paint("\n--- 模糊搜索（菜名 / 简介 / 分类 / 标签）---", Color.BOLD))
    keyword = ask_text("关键字（多个词用空格分隔）: ")
    if not keyword:
        warn("关键字为空，已取消。")
        return
    hits = service.search_dishes(dishes, keyword)
    print()
    info(f"找到 {len(hits)} 道菜：")
    show_table(hits)


def filter_flow(dishes: list[Dish]) -> None:
    print(paint("\n--- 组合筛选（回车表示不限）---", Color.BOLD))
    category = ask_category() or None
    min_price = ask_float("最低价")
    max_price = ask_float("最高价")
    max_spicy = ask_int("最高辣度（0~3）", minimum=0, maximum=3)
    available_only = ask_yes_no("只看在售？", default=False)

    hits = service.filter_dishes(
        dishes,
        category=category,
        min_price=min_price,
        max_price=max_price,
        max_spicy=max_spicy,
        available_only=available_only,
    )
    print()
    info(f"符合条件的有 {len(hits)} 道菜：")
    show_table(hits)


def sort_flow(dishes: list[Dish]) -> None:
    print(paint("\n--- 排序显示 ---", Color.BOLD))
    print("  排序字段：1.价格  2.评分  3.名称")
    field_no = ask_int("选择字段", minimum=1, maximum=3, default=1)
    by = {1: "price", 2: "rating", 3: "name"}[field_no]
    print("  方向：1.升序  2.降序")
    order = ask_int("选择方向", minimum=1, maximum=2, default=1)

    show_table(service.sort_dishes(dishes, by=by, reverse=(order == 2)))


def stats_flow(dishes: list[Dish]) -> None:
    print(paint("\n--- 统计报表 ---", Color.BOLD))
    data = service.stats(dishes)
    if data["count"] == 0:
        info("还没有菜品。")
        return

    print(f"  菜品总数：{data['count']} 道（在售 {data['available']} 道）")
    print(f"  平均价格：¥{data['avg_price']:.2f}")
    print(f"  平均评分：{data['avg_rating']}")

    print("\n  分类分布：")
    for name, count in data["by_category"].items():
        # 用方块画一个简易条形图，纯 ASCII 字符，哪里都能显示
        print(f"    {_pad(name, 10)} {'█' * count} {count}")

    print("\n  评分最高：")
    for dish in data["top_rated"]:
        print(f"    {dish.rating:.1f}  {dish.name}")


def random_flow(dishes: list[Dish]) -> None:
    print(paint("\n--- 今天吃这个 ---", Color.BOLD))
    dish = service.random_dish(dishes)
    if dish is None:
        info("还没有菜品。")
        return
    show_detail(dish)


def export_csv_flow(dishes: list[Dish]) -> None:
    name = ask_text("文件名 [dishes.csv]: ", "dishes.csv")
    path = storage.DATA_DIR / name
    storage.export_csv(dishes, path)
    ok(f"已导出 {len(dishes)} 道菜到：{path}")


def export_html_flow(dishes: list[Dish]) -> None:
    name = ask_text("文件名 [report.html]: ", "report.html")
    path = storage.DATA_DIR / name
    report.write_html(dishes, service.stats(dishes), path)
    ok(f"网页报表已生成：{path}")
    info("双击这个 .html 文件就能在浏览器里打开，不用装任何东西。")


# ============================================================
# 五、菜单与主循环
# ============================================================

def print_banner() -> None:
    line = "=" * 52
    print()
    print(paint("  " + line, Color.CYAN))
    print(paint("        Food Manager  美食管理系统  v1.2", Color.BOLD + Color.CYAN))
    print(paint("  " + line, Color.CYAN))


# 菜单数据：英文在前、中文在后。改顺序/加功能只动这里。
MENU_ITEMS = [
    ("1", "View all", "查看全部"),
    ("2", "Add dish", "添加菜品"),
    ("3", "Edit dish", "编辑菜品"),
    ("4", "Delete dish", "删除菜品"),
    ("5", "Search", "模糊搜索"),
    ("6", "Filter", "组合筛选"),
    ("7", "Sort", "排序显示"),
    ("8", "Statistics", "统计报表"),
    ("9", "Random pick", "随机推荐"),
    ("10", "Export CSV", "导出 CSV"),
    ("11", "Export report", "导出网页"),
    ("0", "Exit", "退出"),
]


def print_menu() -> None:
    print()
    print(paint("  " + "=" * 52, Color.CYAN))
    for key, english, chinese in MENU_ITEMS:
        label = f"  [{key}]".ljust(8) + english.ljust(20)
        print(paint(label + chinese, Color.RESET))
    print(paint("  " + "=" * 52, Color.CYAN))


def run(dishes: list[Dish], save: SaveFn) -> None:
    """反复显示菜单并分发操作，直到用户选择 0（评分表里的 Repeating App Menu）。"""
    print_banner()
    while True:
        print_menu()
        choice = input("  请选择: ").strip()

        if choice == "1":
            show_table(dishes)
        elif choice == "2":
            dishes = add_flow(dishes, save)
        elif choice == "3":
            dishes = edit_flow(dishes, save)
        elif choice == "4":
            dishes = delete_flow(dishes, save)
        elif choice == "5":
            search_flow(dishes)
        elif choice == "6":
            filter_flow(dishes)
        elif choice == "7":
            sort_flow(dishes)
        elif choice == "8":
            stats_flow(dishes)
        elif choice == "9":
            random_flow(dishes)
        elif choice == "10":
            export_csv_flow(dishes)
        elif choice == "11":
            export_html_flow(dishes)
        elif choice == "0":
            print(paint("\n  再见，欢迎下次光临！", Color.GREEN))
            return
        else:
            error("无效选项，请输入 0~11。")

        input(paint("\n  按回车继续…", Color.DIM))
