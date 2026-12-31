import asyncio
import secrets
import sqlite3
from collections import deque
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from time import monotonic
from typing import Literal

import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import Config
from .games.base import Action, Invalid, Settings, View, require
from .games.registry import GAMES
from .room import Room
from .storage import Storage


class Join(BaseModel):
    """Заявка на свободное место."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=16, pattern=r"^[\p{L}\p{N} _.-]+$")
    avatar: int = Field(ge=0, lt=8)


class Hello(BaseModel):
    """Токен передаётся только в первом сообщении."""

    model_config = ConfigDict(extra="forbid", str_max_length=100)
    role: Literal["player", "tv"]
    roomCode: str
    sessionToken: str
    type: Literal["hello"]


class Envelope(BaseModel):
    """Команда протокола v1."""

    model_config = ConfigDict(extra="forbid", strict=True, str_max_length=100)
    type: Literal["action"]
    v: Literal[1]
    actionId: str = Field(min_length=1)
    roomId: str
    phaseId: str
    roundId: str
    action: str
    payload: View
    lobbyRevision: int


class Peer:
    """Отдельная очередь, медленный экран отключается при переполнении."""

    def __init__(self, ws: WebSocket, pid: str, control: bool):
        self.ws = ws
        self.pid = pid
        self.control = control
        self.queue: asyncio.Queue[View] = asyncio.Queue(64)
        self.closed = False

    def send(self, item: View) -> None:
        """Ставит готовый снимок в очередь без сетевого ожидания."""
        if self.closed:
            return
        if self.queue.full():
            self.closed = True
            asyncio.create_task(self.ws.close(code=1013))
        else:
            self.queue.put_nowait(item)

    async def write(self) -> None:
        """Сохраняет порядок сообщений на одном сокете."""
        try:
            while True:
                await asyncio.wait_for(self.ws.send_json(await self.queue.get()), 5)
        except (TimeoutError, RuntimeError, WebSocketDisconnect):
            with suppress(RuntimeError, WebSocketDisconnect):
                await self.ws.close(code=1013)


def create_app(cfg: Config, clock: Callable[[], float] = monotonic) -> FastAPI:
    """Собирает автономную комнату, подменные часы доступны только тестам."""
    room = Room(Settings())
    store = Storage(cfg.db_path, room.id)
    ip = cfg.address()
    base = f"http://{ip}:{cfg.port}"
    origins = {base, f"http://localhost:{cfg.port}", f"http://127.0.0.1:{cfg.port}"}
    display, remote = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    peers: set[Peer] = set()
    lock = asyncio.Lock()
    seen: dict[str, dict[tuple[str, str], View]] = {}
    attempts: dict[str, deque[float]] = {}
    writes: asyncio.Queue[tuple[str, View]] = asyncio.Queue()
    last = -1

    def broadcast(t: float) -> None:
        nonlocal last
        if room.rev == last:
            return
        last = room.rev
        for client in peers:
            client.send(room.snapshot(client.pid, client.control, t))
        for job in room.pending:
            writes.put_nowait(job)
        room.pending.clear()

    async def tick() -> None:
        while True:
            await asyncio.sleep(0.1)
            async with lock:
                t = clock()
                room.advance(t)
                broadcast(t)

    async def persist() -> None:
        while True:
            kind, d = await writes.get()
            try:
                await asyncio.to_thread(store.save, kind, d)
            except sqlite3.Error:
                print("Ошибка записи SQLite. Проверьте доступность каталога данных.")
            finally:
                writes.task_done()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        room.settings = store.open()
        timer = asyncio.create_task(tick())
        writer = asyncio.create_task(persist())
        try:
            yield
        finally:
            timer.cancel()
            writes.put_nowait(("close", {}))
            await writes.join()
            writer.cancel()
            await asyncio.gather(timer, writer, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.room = room

    @app.exception_handler(Invalid)
    async def invalid(_: Request, e: Invalid) -> JSONResponse:
        return JSONResponse({"code": str(e)}, status_code=400)

    @app.get("/health")
    async def health() -> View:
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/api/bootstrap")
    async def info() -> View:
        return {
            "version": 1,
            "roomId": room.id,
            "code": room.code,
            "url": f"{base}/play?room={room.code}",
            "avatars": [p.avatar for p in room.players.values()],
            "display": display,
            "games": {
                k: {
                    "title": g.title,
                    "goal": g.goal,
                    "hint": g.controller,
                    "competition": g.competition,
                }
                for k, g in GAMES.items()
            },
        }

    @app.post("/api/rooms/{code}/host-claim")
    async def claim(code: str, request: Request) -> View:
        require(
            code == room.code
            and request.client
            and request.client.host in ("127.0.0.1", "::1")
            and request.headers.get("origin")
            in {f"http://localhost:{cfg.port}", f"http://127.0.0.1:{cfg.port}"},
            "FORBIDDEN",
        )
        return {"sessionToken": remote}

    @app.post("/api/rooms/{code}/join")
    async def join(code: str, body: Join, request: Request) -> View:
        require(request.headers.get("origin") in origins, "FORBIDDEN")
        async with lock:
            t = clock()
            recent = attempts.setdefault(request.client.host if request.client else "", deque())
            while recent and recent[0] < t - 30:
                recent.popleft()
            require(len(recent) < 24, "SLOW_DOWN")
            recent.append(t)
            require(code == room.code, "BAD_CODE")
            pid = room.join(body.name, body.avatar, t)
            broadcast(t)
            return {"playerId": pid, "sessionToken": room.players[pid].token, "roomId": room.id}

    @app.websocket("/ws")
    async def websocket(ws: WebSocket) -> None:
        if ws.headers.get("origin") not in origins:
            await ws.close()
            return
        await ws.accept()
        try:
            h = Hello.model_validate_json(await asyncio.wait_for(ws.receive_text(), 5))
            require(h.roomCode == room.code)
            pid = ""
            if h.role == "player":
                pid = next((k for k, p in room.players.items() if p.token == h.sessionToken), "")
                require(pid)
            else:
                require(h.sessionToken in (remote, display))
        except (Invalid, ValidationError, TimeoutError, KeyError):
            await ws.close(code=4001)
            return
        except WebSocketDisconnect:
            return
        client = Peer(ws, pid, h.sessionToken == remote)
        writer = asyncio.create_task(client.write())
        recent = deque[float]()
        async with lock:
            t = clock()
            if pid:
                for other in list(peers):
                    if other.pid == pid:
                        peers.remove(other)
                        asyncio.create_task(other.ws.close(code=4002))
                room.presence(pid, True, t)
            else:
                room.last_tv = None
                room.rev += 1
            peers.add(client)
            broadcast(t)
        try:
            while True:
                data = await asyncio.wait_for(ws.receive_text(), 30)
                if len(data.encode()) > 16384:
                    break
                if data == "ping":
                    client.send({"type": "pong"})
                    continue
                try:
                    env = Envelope.model_validate_json(data)
                except ValidationError:
                    client.send({"type": "ack", "code": "INVALID"})
                    continue
                async with lock:
                    if client not in peers:
                        break
                    t = clock()
                    room.advance(t)
                    stamp = t
                    while recent and recent[0] < stamp - 1:
                        recent.popleft()
                    if len(recent) >= 18:
                        client.send({"type": "ack", "code": "SLOW_DOWN", "actionId": env.actionId})
                        continue
                    recent.append(stamp)
                    cache = seen.setdefault(pid or ("control" if client.control else "display"), {})
                    key = (env.roundId, env.actionId)
                    if key not in cache:
                        code = "OK"
                        try:
                            require(
                                env.roomId == room.id
                                and env.roundId == room.round_id
                                and env.phaseId == room.phase_id,
                                "STALE_PHASE",
                            )
                            require(env.lobbyRevision == room.epoch, "STALE_PHASE")
                            a = Action(action=env.action, **env.payload)
                            room.command(pid, client.control, a, t)
                        except Invalid as exc:
                            code = str(exc)
                        except (ValidationError, TypeError):
                            code = "INVALID"
                        cache[key] = {"type": "ack", "code": code, "actionId": env.actionId}
                        if len(cache) > 8192:
                            cache.pop(next(iter(cache)))
                    client.send(cache[key])
                    broadcast(t)
                    if pid and pid not in room.players:
                        break
        except (WebSocketDisconnect, TimeoutError, KeyError, RuntimeError):
            pass
        finally:
            writer.cancel()
            async with lock:
                if client in peers:
                    peers.remove(client)
                    t = clock()
                    if pid in room.players:
                        room.presence(pid, False, t)
                    if not pid and not any(not c.pid for c in peers):
                        room.last_tv = t
                    broadcast(t)
            with suppress(RuntimeError, WebSocketDisconnect):
                await ws.close()

    @app.get("/")
    @app.get("/tv")
    @app.get("/play")
    async def index() -> FileResponse:
        return FileResponse("frontend/dist/index.html")

    for folder in ("assets", "photos"):
        directory = Path("frontend/dist") / folder
        if directory.is_dir():
            app.mount("/" + folder, StaticFiles(directory=directory))
    return app


if __name__ == "__main__":
    config = Config()
    print(
        f"TV  http://localhost:{config.port}/tv   Телефоны  http://{config.address()}:{config.port}/play"
    )
    uvicorn.run(
        create_app(config),
        host="0.0.0.0",
        port=config.port,
        workers=1,
        ws_max_size=16384,
        proxy_headers=False,
        access_log=False,
    )
