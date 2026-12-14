"""Background loops started by the app lifespan (coordinator/README.md requirement 18)."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from shared.clock import iso_sim

log = logging.getLogger("coordinator.loops")

MAX_HOURS_AT_ONCE = 48


def _hour_floor(dt):
    return dt.replace(minute=0, second=0, microsecond=0)


async def supervise(name: str, factory, restart_delay: float = 1.0) -> None:
    """Runs a loop forever; if it crashes, log it and restart it."""
    while True:
        try:
            await factory()
            log.warning("loop %s returned; restarting", name)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("loop %s crashed; restarting in %.0fs", name, restart_delay)
        await asyncio.sleep(restart_delay)


async def clock_tick_loop(ctx, interval: float = 0.5) -> None:
    """Calls ledger.on_sim_hour once per crossed sim hour, in order (max 48 at once), and emits clock.tick."""
    last = _hour_floor(ctx.clock.now())
    while True:
        await asyncio.sleep(interval)
        cur = _hour_floor(ctx.clock.now())
        if cur < last:  # clock was set backwards: start counting again from here
            last = cur
            continue
        if cur == last:
            continue
        hours = []
        h = last + timedelta(hours=1)
        while h <= cur and len(hours) < MAX_HOURS_AT_ONCE:
            hours.append(h)
            h += timedelta(hours=1)
        for hour_start in hours:
            try:
                await asyncio.to_thread(ctx.mods.ledger.on_sim_hour, ctx, hour_start)
            except Exception:
                log.exception("ledger.on_sim_hour failed for %s", hour_start)
            ctx.emit("clock.tick", {"sim_hour": iso_sim(hour_start)})
        last = cur  # if more than 48 hours were skipped, the rest are dropped


async def status_watcher(ctx, interval: float = 1.0) -> None:
    """Recomputes every provider's derived status and emits provider.status when it changes."""
    previous: dict[str, str] = {}
    while True:
        conn = ctx.db()
        try:
            rows = conn.execute("SELECT * FROM providers").fetchall()
        finally:
            conn.close()
        for row in rows:
            status = ctx.provider_status(row)
            before = previous.get(row["id"])
            if before is not None and before != status:
                ctx.emit("provider.status", {"provider_id": row["id"], "status": status, "previous": before})
            previous[row["id"]] = status
        await asyncio.sleep(interval)


def start_all(ctx) -> list[asyncio.Task]:
    tasks = [
        asyncio.create_task(supervise("clock", lambda: clock_tick_loop(ctx))),
        asyncio.create_task(supervise("status", lambda: status_watcher(ctx))),
    ]
    integrity_bg = getattr(ctx.mods.integrity, "run_background", None)
    if integrity_bg:
        tasks.append(asyncio.create_task(supervise("integrity", lambda: integrity_bg(ctx))))
    if ctx.mods.ai is not None and ctx.config.get("ai", {}).get("enabled", False):
        tasks.append(asyncio.create_task(supervise("ai", lambda: ctx.mods.ai.run_background(ctx))))
    return tasks
