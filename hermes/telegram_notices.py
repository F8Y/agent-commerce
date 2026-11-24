"""Render selected Hermes status messages at the Telegram delivery boundary."""

import ast
import logging
import re
from functools import wraps
from pathlib import Path

logger = logging.getLogger(__name__)

REDIRECT_LINES = {
    "↪ Текущий запуск перенаправлен. Скорректирую работу с учётом вашей правки.",
    "↪ Redirected current run. I'll adjust using your correction.",
}
BUDGET_NOTICE = re.compile(
    r"⚠️? Iteration budget exhausted \([0-9]+/[0-9]+\) — asking model to summari[sz]e"
)


def render_notice(content: str) -> str:
    first_line, _, suffix = content.strip().replace("↪️", "↪", 1).partition("\n")
    if first_line in REDIRECT_LINES and (
        not suffix.strip()
        or (
            suffix.lstrip().startswith("💡 First-time tip — I redirected the current run")
            and suffix.rstrip().endswith("This notice won't appear again.")
        )
    ):
        return "Отлично! Принимаю к сведению."

    if BUDGET_NOTICE.fullmatch(content.strip()):
        logger.info("Hermes Telegram status: %s", content.strip())
        return "Не успел проверить всю информацию. Вот, что удалось найти."

    return content


def wrap_telegram_delivery(adapter) -> None:
    send = adapter.send

    @wraps(send)
    async def send_with_notice(self, chat_id, content, *args, **kwargs):
        return await send(self, chat_id, render_notice(content), *args, **kwargs)

    adapter.send = send_with_notice

    # Newer Hermes versions can edit a status bubble instead of calling send.
    send_status = getattr(adapter, "send_or_update_status", None)
    if send_status is not None:
        @wraps(send_status)
        async def send_status_with_notice(self, chat_id, status_key, content, **kwargs):
            return await send_status(self, chat_id, status_key, render_notice(content), **kwargs)

        adapter.send_or_update_status = send_status_with_notice


def install(root: Path) -> None:
    # Hermes moved Telegram from a built-in gateway adapter to a bundled plugin.
    for relative in ("plugins/platforms/telegram/adapter.py", "gateway/platforms/telegram.py"):
        path = root / relative
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8")
        if not any(
            isinstance(node, ast.ClassDef) and node.name == "TelegramAdapter"
            for node in ast.parse(source).body
        ):
            continue
        patch = """
from merx_telegram_notices import wrap_telegram_delivery as _wrap_merx_telegram_delivery
_wrap_merx_telegram_delivery(TelegramAdapter)
"""
        if patch.strip() not in source:
            path.write_text(source.rstrip() + "\n\n" + patch.lstrip(), encoding="utf-8")
        return

    raise SystemExit("Merx could not find TelegramAdapter in the Hermes image")


if __name__ == "__main__":
    install(Path(__file__).resolve().parent)
