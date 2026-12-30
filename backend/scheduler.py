"""Agendamento persistente por ambiente para o servidor local do Achadinho da Bi."""

from contextlib import asynccontextmanager
from datetime import datetime
import logging
import threading

from .db import engine, settings, select, insert, update, users, user_roles, now
from .domain import require, zone

units = {"Minuto": 60, "Hora": 3600, "Dia": 86400}
lock = threading.RLock()
logger = logging.getLogger("hub.scheduler")


def task(c, space):
    return (
        c.scalar(select(settings.c.data).where(settings.c.id == "task:" + space)) or {}
    )


def save_task(h, b):
    interval = b.get("value")
    unit = b.get("unit")
    require(
        type(interval) is int and 1 <= interval <= 999999,
        "Use um número inteiro de 1 a 999999.",
    )
    require(
        unit in units and type(b.get("active")) is bool,
        "Confira o tipo e a situação da tarefa.",
    )
    try:
        dt = datetime.strptime(b["start"], "%Y-%m-%dT%H:%M")
        require(1970 <= dt.year <= 9998)
        start = int(dt.replace(tzinfo=zone).timestamp())
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        raise ValueError("Informe uma data e hora de início válidas.")
    previous = (
        h.c.scalar(
            select(settings.c.data)
            .where(settings.c.id == "task:" + h.space)
            .with_for_update()
        )
        or {}
    )
    current = now()
    period = units[unit] * interval
    due = start
    if (
        start <= current
        and previous.get("start") == b["start"]
        and previous.get("value") == interval
        and previous.get("unit") == unit
    ):
        due = previous.get("next") or start
        if not previous.get("active"):
            due = start + ((current - start) // period + 1) * period
    require(
        max(due, current) + period < 253402300799,
        "Intervalo muito longo para esta data.",
    )
    data = dict(
        value=interval,
        unit=unit,
        start=b["start"],
        active=b["active"],
        actor=h.user["id"],
        next=due if b["active"] else None,
        last=previous.get("last"),
        lastSuccess=previous.get("lastSuccess"),
        trigger=previous.get("trigger"),
    )
    key = "task:" + h.space
    if previous:
        h.c.execute(update(settings).where(settings.c.id == key).values(data=data))
    else:
        h.c.execute(insert(settings).values(id=key, data=data))
    return data


def tick(space, clock=None, external=False):
    from .service import Hub

    with lock, engine.begin() as c:
        key = "task:" + space
        data = c.scalar(
            select(settings.c.data).where(settings.c.id == key).with_for_update()
        )
        current = now() if clock is None else clock
        if external and data:
            data["trigger"] = current
            c.execute(update(settings).where(settings.c.id == key).values(data=data))
        if not data or not data["active"] or data["next"] > current:
            return
        period = units[data["unit"]] * data["value"]
        # Coalesce missed runs without drifting away from the original start.
        data["next"] += ((current - data["next"]) // period + 1) * period
        user = (
            c.execute(
                select(users.c.id, users.c.name, user_roles.c.role)
                .join(user_roles)
                .where(users.c.id == data["actor"], users.c.active == 1)
            )
            .mappings()
            .first()
        )
        result = {"time": current}
        if not user:
            data.update(active=False, next=None)
            result["error"] = "Tarefa pausada. O usuário responsável está inativo."
        else:
            hub = Hub(c, dict(user), space)
            try:
                with c.begin_nested():
                    summary = hub.search(automatic=True)
                    summary.pop("rules", None)
                    result.update(summary)
                    if (
                        summary["externa"]
                        and not summary["errors"]
                        and not summary.get("conflicts")
                        and not summary.get("limited")
                    ):
                        data["lastSuccess"] = now()
                    if summary["errors"]:
                        result["error"] = " • ".join(summary["errors"])
            except ValueError as exc:
                result["error"] = (
                    "Busca em andamento."
                    if str(exc) == "Busca em andamento."
                    else "Parâmetros da busca inválidos."
                )
                result["level"] = "error"
            except Exception:
                result["error"] = "Falha na busca. Confira as regras."
                hub.log(
                    "synchronization_jobs",
                    dict(origem="Tarefa", resultado=result["error"]),
                )
                logger.warning("Falha na busca agendada em %s", space)
        data["last"] = result
        c.execute(update(settings).where(settings.c.id == key).values(data=data))
        return result


def loop(stop):
    while not stop.is_set():
        for space in ("real", "demo"):
            try:
                tick(space)
            except Exception:
                logger.warning("Não foi possível consultar a tarefa em %s", space)
        stop.wait(5)


@asynccontextmanager
async def lifespan(app):
    stop = threading.Event()
    worker = threading.Thread(target=loop, args=(stop,), daemon=True, name="hub-tarefa")
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=10)
