import asyncio
import json
import sqlite3
import sys
import time

from mistralai import agents

from omni import config
from main import build_agent

SUMMARY_MESSAGES = 30


def _db() -> sqlite3.Connection:
    config.DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_FILE)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, role TEXT, content TEXT, session_id TEXT)"
    )
    conn.commit()
    return conn


def _history(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (SUMMARY_MESSAGES,)
    ).fetchall()
    return [{"role": r[0], "content": r[1]} for r in reversed(rows)]


def _summary_block(history: list[dict]) -> str | None:
    if not history:
        return None
    lines = ["ملخص المحادثة السابقة (استأنف منها مباشرة، لا تطلب من المستخدم إعادة الشرح):"]
    for m in history:
        who = "المستخدم" if m["role"] == "user" else "أنت"
        text = m["content"][:1200]
        lines.append(f"{who}: {text}")
    return "\n".join(lines)


async def main() -> None:
    conn = _db()
    history = _history(conn)
    extra = _summary_block(history)
    agent = build_agent()
    session_kwargs = {}
    if extra:
        session_kwargs["agent"] = {"additional_instructions": extra}
    session = await agent.start_session(**session_kwargs)
    session_id = getattr(session, "id", None) or getattr(session, "session_id", None)

    print("omni-analyst جاهز. اكتب سؤالك، و /exit للخروج، و /new لبدء جلسة جديدة.")
    if extra:
        print(f"(استأنفنا آخر {len(history)} رسالة من الذاكرة.)")

    loop = asyncio.get_running_loop()
    while True:
        try:
            message = await loop.run_in_executor(None, input, "أنت> ")
        except (EOFError, KeyboardInterrupt):
            break
        message = message.strip()
        if not message:
            continue
        if message == "/exit":
            break
        if message == "/new":
            await session.cancel()
            session = await agent.start_session()
            session_id = getattr(session, "id", None) or getattr(session, "session_id", None)
            conn.execute("DELETE FROM messages")
            conn.commit()
            print("جلسة جديدة، والذاكرة اتفضت.")
            continue

        conn.execute(
            "INSERT INTO messages (ts, role, content, session_id) VALUES (?, ?, ?, ?)",
            (time.time(), "user", message, str(session_id)),
        )
        conn.commit()

        state = await session.run(message)
        match state:
            case agents.Completed(text=text):
                answer = text or "(لا رد)"
            case agents.Failed(error=error):
                answer = f"فشلت الجولة: {error.code}: {error.message}"
                if error.retryable:
                    answer += "\n(الخطأ قابل لإعادة المحاولة — أعد إرسال الرسالة.)"
            case agents.Blocked():
                answer = "الجولة متوقفة بانتظار موافقة أو إدخال منك (Blocked)."
            case _:
                answer = f"حالة غير متوقعة: {type(state).__name__}: {json.dumps(getattr(state, 'text', ''), ensure_ascii=False)}"

        print(answer + "\n")
        conn.execute(
            "INSERT INTO messages (ts, role, content, session_id) VALUES (?, ?, ?, ?)",
            (time.time(), "assistant", answer, str(session_id)),
        )
        conn.commit()

    await session.cancel()
    conn.close()
    print("خروج.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(130)
