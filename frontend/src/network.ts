import { useEffect, useRef, useState } from "react";
export type Options = {
  level: number;
  pace: number;
  competitive: boolean;
  winter: boolean;
  reduced: boolean;
  duration: number;
  fields: number;
};
export type Player = {
  name: string;
  id: string;
  avatar: number;
  vote: string;
  status: string;
  online: boolean;
};
export type Info = {
  code: string;
  roomId: string;
  url: string;
  avatars: number[];
  display: string;
  games: Record<
    string,
    { title: string; goal: string; hint: string; competition: boolean }
  >;
};
export type View = Record<string, any>;
export type Snapshot = {
  phase: string;
  roomId: string;
  phaseId: string;
  roundId: string;
  revision: number;
  lobbyRevision: number;
  serverTimeMs: number;
  deadlineMs: number;
  me: string;
  control: boolean;
  private: View;
  public: {
    players: Player[];
    host: string;
    gameId: string;
    board: View;
    settings: Options;
    reason: string;
    requested: boolean;
    rounds: number;
    achievements: number;
    aborted: boolean;
  };
};
export type Send = (action: string, payload?: View) => void;
export const tv = location.pathname != "/play";
const errors: Record<string, string> = {
  NO_HINT: "Сейчас подсказки не нужны",
  ROOM_FULL: "Все четыре места заняты",
  BAD_CODE: "Проверьте код комнаты",
  TAKEN: "Аватар уже занят",
  FORBIDDEN: "Сейчас это действие недоступно",
  WAIT: "Ждём возвращения игрока",
  INVALID_OPTION: "Проверьте свой выбор",
  STALE_TASK: "Задание уже выполнено",
  STALE_PHASE: "Этап уже завершился",
  SLOW_DOWN: "Чуть медленнее",
  NEED_TEAMS: "Выберите две команды по два человека",
  NEED_PLAYERS: "Нужны два участника",
  CONFIRM: "Подтвердите запуск без ответа",
};
export function useRoom() {
  const [info, setInfo] = useState<Info>(),
    [snap, setSnap] = useState<Snapshot>(),
    [online, setOnline] = useState(false),
    [error, setError] = useState(""),
    [token, setToken] = useState("");
  const socket = useRef<WebSocket | null>(null),
    offset = useRef(0);
  useEffect(() => {
    if (error) {
      const id = setTimeout(() => setError(""), 3500);
      return () => clearTimeout(id);
    }
  }, [error]);
  useEffect(() => {
    let stop = false,
      timer = 0;
    async function boot() {
      try {
        const i: Info = await (
          await fetch("/api/bootstrap", { cache: "no-store" })
        ).json();
        let auth = localStorage.getItem("play-" + i.roomId) || "";
        if (tv) {
          auth = i.display;
          if (["localhost", "127.0.0.1"].includes(location.hostname)) {
            const r = await fetch("/api/rooms/" + i.code + "/host-claim", {
              method: "POST",
            });
            if (r.ok) auth = (await r.json()).sessionToken;
          }
        }
        if (!stop) {
          setInfo(i);
          setToken(auth);
        }
      } catch {
        timer = window.setTimeout(boot, 1500);
      }
    }
    boot();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, []);
  useEffect(() => {
    if (!info || !token) return;
    let stop = false,
      timer = 0,
      attempt = 0,
      last = -1,
      probe = 0,
      rtt = 0,
      heard = 0;
    function connect() {
      if (stop) return;
      const ws = new WebSocket("ws://" + location.host + "/ws");
      socket.current = ws;
      ws.onopen = () => {
        heard = Date.now();
        ws.send(
          JSON.stringify({
            type: "hello",
            role: tv ? "tv" : "player",
            roomCode: info!.code,
            sessionToken: token,
          }),
        );
      };
      ws.onmessage = (e) => {
        heard = Date.now();
        const m = JSON.parse(e.data);
        if (m.type == "pong") {
          rtt = Math.min(1000, Date.now() - probe);
          return;
        }
        if (m.type == "ack") {
          if (m.code != "OK") setError(errors[m.code] || "Действие недоступно");
          return;
        }
        if (m.type != "snapshot" || m.revision < last) return;
        last = m.revision;
        offset.current = m.serverTimeMs - Date.now() + rtt / 2;
        attempt = 0;
        setOnline(true);
        setSnap(m);
      };
      ws.onclose = (e) => {
        if (stop) return;
        setOnline(false);
        if (e.code === 4001) {
          localStorage.removeItem("play-" + info!.roomId);
          location.reload();
          return;
        }
        if (e.code === 4002) {
          setError("Сеанс открыт на другом экране");
          return;
        }
        timer = window.setTimeout(
          connect,
          Math.min(8000, 500 * 2 ** attempt++) * (0.9 + Math.random() * 0.2),
        );
      };
    }
    function ping() {
      const ws = socket.current;
      if (ws?.readyState === 1) {
        if (Date.now() - heard > 30000) {
          ws.close();
          return;
        }
        probe = Date.now();
        ws.send("ping");
      }
    }
    connect();
    const id = setInterval(ping, 10000);
    document.addEventListener("visibilitychange", ping);
    return () => {
      stop = true;
      clearInterval(id);
      clearTimeout(timer);
      socket.current?.close();
      document.removeEventListener("visibilitychange", ping);
    };
  }, [info, token]);
  async function join(name: string, avatar: number, code: string) {
    try {
      const res = await fetch(
        "/api/rooms/" + encodeURIComponent(code) + "/join",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, avatar }),
        },
      );
      const data = await res.json();
      if (!res.ok) {
        setError(errors[data.code] || "Имя от 1 до 16 букв или цифр");
        setInfo(await (await fetch("/api/bootstrap")).json());
        return;
      }
      localStorage.setItem("play-" + data.roomId, data.sessionToken);
      setToken(data.sessionToken);
    } catch {
      setError("Сервер недоступен");
    }
  }
  const send: Send = (action, payload = {}) => {
    if (!snap || socket.current?.readyState !== 1) return;
    const { roomId, phaseId, roundId, lobbyRevision } = snap;
    socket.current.send(
      JSON.stringify({
        v: 1,
        type: "action",
        action,
        actionId: crypto.getRandomValues(new Uint32Array(4)).join("-"),
        roomId,
        roundId,
        phaseId,
        lobbyRevision,
        payload,
      }),
    );
    if (action == "leave") {
      localStorage.removeItem("play-" + roomId);
      setTimeout(() => location.reload(), 150);
    }
  };
  return { info, snap, send, join, online, error, token, offset };
}
