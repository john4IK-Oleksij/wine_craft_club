from __future__ import annotations

import logging
import traceback
from typing import Any

from django.contrib.auth.models import User
from django.http import HttpRequest

logger = logging.getLogger("django.request")


def log_system_error(
    source: str,
    message: str,
    exc: BaseException | None = None,
    request: HttpRequest | None = None,
    level: str = "ERROR",
) -> None:
    """
    Централізоване логування системних збоїв:
    1) Записує у стандартний Python logging (для Railway Logs).
    2) Зберігає запис у SystemErrorLog для панелі Технічного адміністратора.
    """
    tb_text = ""
    if exc is not None:
        tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    elif level == "ERROR":
        tb_text = traceback.format_exc()
        if tb_text.strip() == "NoneType: None":
            tb_text = ""

    path = request.path[:300] if request is not None else ""
    req_user: Any = getattr(request, "user", None) if request is not None else None
    user_obj = req_user if isinstance(req_user, User) and req_user.is_authenticated else None

    log_fn = logger.warning if level == "WARNING" else logger.error
    log_fn("[%s] %s (path=%s)", source, message, path or "-")

    try:
        from accounts.models import SystemErrorLog

        SystemErrorLog.objects.create(
            level=level,
            source=source[:120],
            path=path,
            user=user_obj,
            message=message,
            traceback_text=tb_text,
        )
    except Exception as db_exc:
        logger.error("Не вдалося зберегти SystemErrorLog у БД: %s", db_exc)
