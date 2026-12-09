"""命令行入口：跑起来就是一个能聊的导游。

用法：
    python main.py
    /reset  清空对话  /history 查看历史   /usage 看 token 消耗     exit 退出
"""

from guide import ChatGuide


def main() -> None:
    guide = ChatGuide()

    print("深度游 AI · v0.1（输入 exit 退出，/reset 重开，/history 历史记录/usage 看消耗）")
    print("-" * 52)

    while True:
        try:
            user_input = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "退出"}:
            break
        if user_input == "/reset":
            guide.reset()
            print("（对话已清空）")
            continue
        if user_input=="/history":
            print(f"上下文长短是{len(guide.messages)}条")
            for i,msg in enumerate(guide.messages,start=1):
                text=msg["content"].replace("\n"," ")
                if len(text)>50:
                    text=text[:50]+"...."
                print(f"  {i}. [{msg['role']}] {text}")
            continue
        if user_input == "/usage":
            u = guide.usage
            print(f"（累计 token：输入 {u['prompt']} / 输出 {u['completion']} / 合计 {u['total']}）")
            continue

        print("\n导游：", end="", flush=True)
        try:
            for piece in guide.stream_reply(user_input):
                print(piece, end="", flush=True)
            print()
        except Exception as exc:  # 网络/额度/密钥出错时别让程序直接崩
            print(f"\n[出错] {type(exc).__name__}: {exc}")
            print("检查：.env 里的 API_KEY 是否是完整的 Key（不是 Key ID）、网络是否可用、额度是否用完。")

    print(f"\n本次共消耗 {guide.usage['total']} tokens。下次见。")


if __name__ == "__main__":
    main()