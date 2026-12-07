"""
程序入口（main.py）
==================
只做两件事：把数据读进来，把界面跑起来。
不写业务规则 —— 业务规则在 service.py，数据怎么存归 storage.py。

这叫「组装」：main 是唯一知道 storage 和 ui 都存在的文件。
"""

import storage
import ui


def main() -> None:
    # 启动：文件 → 内存里的 list[Dish]（文件不存在会自动建种子数据）
    dishes = storage.load_dishes()

    # 把「保存」这个动作作为参数传给界面层（依赖注入）。
    # 界面层只负责调用 save(新的列表)，完全不知道数据最终写去了哪里。
    ui.run(dishes, storage.save_dishes)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        # 用户按 Ctrl+C 或关掉输入流时，干净地退出而不是抛一堆红色报错
        print("\nExited.")
