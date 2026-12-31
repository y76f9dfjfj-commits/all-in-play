import { QuizTeams, quizTeams } from "./quiz";
import { Monster } from "./creative";
import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { QRCodeSVG } from "qrcode.react";
import {
  Pause,
  Volume2,
  VolumeX,
  Shuffle,
  Settings2,
  Trophy,
} from "lucide-react";
import "@fontsource/nunito/cyrillic-800.css";
import "@fontsource/nunito/latin-800.css";
import "@fontsource/nunito/cyrillic-900.css";
import "@fontsource/nunito/latin-900.css";
import "./style.css";
import {
  useRoom,
  tv,
  type Info,
  type Send,
  type Snapshot,
  type Options,
} from "./network";
import { Avatar, Cover, Logo } from "./art";
import { Game } from "./game";

let audio: AudioContext | undefined;
function effect(f: number) {
  if (!audio || audio.state !== "running") return;
  const osc = audio.createOscillator(),
    gain = audio.createGain(),
    t = audio.currentTime;
  osc.connect(gain);
  gain.connect(audio.destination);
  osc.frequency.setValueAtTime(f, t);
  osc.frequency.exponentialRampToValueAtTime(f * 1.35, t + 0.14);
  gain.gain.setValueAtTime(0.0001, t);
  gain.gain.exponentialRampToValueAtTime(0.09, t + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
  osc.start(t);
  osc.stop(t + 0.23);
}
function Join({
  info,
  join,
}: {
  info: Info;
  join: ReturnType<typeof useRoom>["join"];
}) {
  const [name, setName] = useState(""),
    [avatar, setAvatar] = useState(-1),
    [code, setCode] = useState(
      new URLSearchParams(location.search).get("room") || "",
    );
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        join(name.trim(), avatar, code);
      }}
    >
      <Logo />
      <h1>
        Привет!
        <br />
        Как тебя зовут?
      </h1>
      <label>
        Код с экрана
        <input
          value={code}
          required
          maxLength={4}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
        />
      </label>
      <label>
        Имя
        <input
          value={name}
          placeholder="До 16 символов"
          maxLength={16}
          required
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      Выбери аватар
      <div className="grid four">
        {Array.from({ length: 8 }, (_, i) => (
          <button
            type="button"
            aria-label={"Аватар " + (i + 1)}
            className={avatar === i ? "selected" : ""}
            disabled={info.avatars.includes(i)}
            key={i}
            onClick={() => setAvatar(i)}
          >
            <Avatar n={i} />
          </button>
        ))}
      </div>
      <button
        className="primary"
        disabled={!name.trim() || avatar < 0 || code.length !== 4}
      >
        Войти в игру
      </button>
    </form>
  );
}
type Props = { s: Snapshot; send: Send; info: Info };
function People({ s, send }: Pick<Props, "s" | "send">) {
  const u = s.public;
  return (
    <div className="row people">
      {u.players.map((p) => (
        <span key={p.id} className={"person " + (p.online ? "" : "offline")}>
          <Avatar n={p.avatar} />
          {p.name} {p.id === u.host ? "★" : ""}
          {p.status === "ready"
            ? " ✓"
            : p.status === "skipping"
              ? " · отдыхает"
              : ""}
          {s.me === u.host && s.me !== p.id && p.online && (
            <button
              title="Передать управление"
              onClick={() =>
                confirm("Передать управление " + p.name + "?") &&
                send("transfer_host", { value: p.id })
              }
            >
              ☆
            </button>
          )}
        </span>
      ))}
    </div>
  );
}
function Lobby({ s, send, info }: Props) {
  const u = s.public,
    host = s.me === u.host,
    me = u.players.find((p) => p.id === s.me);
  return (
    <div className="lobby">
      <section className="stack">
        <div className="row spread">
          <h1>{tv ? "Во что играем?" : "Выбери игру"}</h1>
          <span className="muted">
            {u.players.filter((p) => p.online).length} / 4 в игре
          </span>
        </div>
        <div className="games">
          {Object.entries(info.games).map(([id, g]) => {
            const count = u.players.filter(
              (p) => p.vote === id && p.online,
            ).length;
            return (
              <button
                key={id}
                disabled={tv}
                data-game={id}
                className={"tile " + (me?.vote === id ? "selected" : "")}
                onClick={() => send("vote_game", { value: id })}
              >
                <Cover id={id} />
                <strong>{g.title}</strong>
                {count > 0 && <b className="votes">{count} ✓</b>}
              </button>
            );
          })}
        </div>
        {host && (
          <>
            <button
              className="primary"
              disabled={!u.players.some((p) => p.online && p.vote)}
              onClick={() => send("select_game")}
            >
              Выбрать по голосам
            </button>
            <button onClick={() => send("random_game")}>
              <Shuffle /> Случайная игра
            </button>
          </>
        )}
        {!tv && !host && <p>Итог голосования подтвердит организатор</p>}
        <People s={s} send={send} />
        {host && (
          <button
            className="quiet"
            onClick={() =>
              confirm("Очистить историю игр и коллекции?") &&
              send("clear_history", { confirmed: true })
            }
          >
            Очистить историю
          </button>
        )}
      </section>
      {tv && (
        <aside className="join center">
          <h2>Присоединяйся</h2>
          <p>Открой камеру телефона</p>
          <div className="qr">
            <QRCodeSVG size={300} value={info.url} level="M" />
          </div>
          <small>Код комнаты</small>
          <h1>{info.code}</h1>
          <strong>{info.url.split("?")[0].replace("http://", "")}</strong>
          <p>Подключись к тому же Wi-Fi</p>
        </aside>
      )}
    </div>
  );
}
function Settings({ s, send, info }: Props) {
  const u = s.public,
    o = u.settings,
    id = u.gameId;
  function change(key: keyof Options, value: number | boolean) {
    send("choose_settings", { settings: { ...o, [key]: value } });
  }
  return (
    <details>
      <summary>
        <Settings2 /> Настройки
      </summary>
      {(["level", "pace"] as const)
        .filter((key) => id !== "quiz" || key !== "level")
        .map((key) => (
          <label key={key}>
            {key === "level" ? "Сложность" : "Темп"}
            <select
              value={o[key]}
              onChange={(e) => change(key, +e.target.value)}
            >
              {(key === "level"
                ? ["Лёгкая", "Обычная", "Сложная"]
                : ["Спокойный", "Обычный", "Быстрый"]
              ).map((x, i) => (
                <option key={i} value={i}>
                  {x}
                </option>
              ))}
            </select>
          </label>
        ))}
      {["factory", "potion", "treasure"].includes(id) && (
        <label>
          Время
          <select
            value={o.duration}
            onChange={(e) => change("duration", +e.target.value)}
          >
            {(id === "treasure" ? [120, 180, 240] : [180, 240, 300]).map(
              (x) => (
                <option key={x} value={x}>
                  {x / 60} мин
                </option>
              ),
            )}
          </select>
        </label>
      )}
      {id === "memory" && (
        <label>
          Полей
          <select
            value={o.fields}
            onChange={(e) => change("fields", +e.target.value)}
          >
            <option>3</option>
            <option>5</option>
          </select>
        </label>
      )}
      {(["competitive", "winter", "reduced"] as const).map((key, i) =>
        i || info.games[id].competition ? (
          <label key={key}>
            <input
              type="checkbox"
              checked={o[key]}
              onChange={(e) => change(key, e.target.checked)}
            />
            {["Соревнование", "Новогодняя тема", "Меньше движения"][i]}
          </label>
        ) : null,
      )}
    </details>
  );
}
function Round(props: Props & { seconds: number }) {
  const { s, send, info, seconds } = props,
    u = s.public,
    id = u.gameId,
    g = info.games[id],
    b = u.board,
    me = u.players.find((p) => p.id === s.me),
    host = u.host === s.me,
    admin = host || s.control;
  const menu = (
    <button onClick={() => send("return_lobby")}>Выбрать игру</button>
  );
  if (s.phase === "RULES") {
    const active = u.players.filter(
      (p) => p.online && p.status === "ready",
    ).length;
    const waiting = u.players.some((p) => p.online && p.status === "undecided");
    return (
      <section className="center stack rules" data-game={id}>
        <Cover id={id} />
        <h1>{g.title}</h1>
        <h2>{tv ? g.goal : g.hint}</h2>
        <p>
          {["Спокойный", "Обычный", "Быстрый"][u.settings.pace]} темп ·{" "}
          {
            ["Лёгкая", "Обычная", "Сложная"][
              id === "quiz" ? 0 : u.settings.level
            ]
          }{" "}
          сложность {u.settings.competitive ? "· Соревнование" : ""}
        </p>
        {!tv && (
          <div className="grid">
            {["ready", "skipping"].map((value, i) => (
              <button
                key={value}
                className={me?.status === value ? "selected" : ""}
                onClick={() => send("set_participation", { value })}
              >
                {i ? "Пропускаю" : "Играю"}
              </button>
            ))}
          </div>
        )}
        <People s={s} send={send} />
        {id === "quiz" && <QuizTeams s={s} send={send} />}
        {host && (
          <>
            <Settings {...props} />
            <button
              className="primary"
              disabled={
                active < 2 ||
                (id === "quiz" &&
                  active === 4 &&
                  (u.players.filter(
                    (p) =>
                      p.online &&
                      p.status === "ready" &&
                      b.teams[p.id] === "owls",
                  ).length !== 2 ||
                    u.players.filter(
                      (p) =>
                        p.online &&
                        p.status === "ready" &&
                        b.teams[p.id] === "snowmen",
                    ).length !== 2))
              }
              onClick={() => send("start_round", { confirmed: waiting })}
            >
              {waiting && active >= 2
                ? "Начать без неответивших"
                : "Начать раунд"}
            </button>
            {menu}
          </>
        )}
      </section>
    );
  }
  if (s.phase === "COUNTDOWN")
    return (
      <section className="center">
        <h1>{g.title}</h1>
        <div key={seconds} className="count">
          {seconds || 1}
        </div>
      </section>
    );
  if (s.phase === "RESULTS") {
    const ratio = b.target ? b.score / b.target : 0;
    return (
      <section className="center results stack">
        <Trophy size={72} color="#ffca59" />
        <h1>
          {u.aborted
            ? "Раунд завершён"
            : id === "quiz"
              ? b.title
              : b.target
                ? ratio >= 1
                  ? "Идеально!"
                  : ratio >= 0.85
                    ? "Суперкоманда!"
                    : ratio >= 0.6
                      ? "Отличная команда!"
                      : "Попробовали!"
                : "Вот что получилось!"}
        </h1>
        {id === "quiz" &&
          Object.entries(b.scores).map(([team, score]) => (
            <h2 key={team}>
              {quizTeams[team]} · {String(score)} / 20
            </h2>
          ))}
        {id !== "quiz" && b.target > 0 && (
          <h2>
            {id === "cipher" && `Открыто ${b.score} из 3 замков · `}
            {b.score} / {b.target} · {Math.round(ratio * 100)}% цели{" "}
            {b.maximum > 0 && " · максимум " + b.maximum}
          </h2>
        )}
        {u.players
          .filter((p) => p.id in b.points)
          .sort((a, c) => b.points[c.id] - b.points[a.id])
          .map((p) => (
            <strong key={p.id}>
              {p.name} · {b.points[p.id]}
            </strong>
          ))}
        {b.archive.map(
          (
            item: { title: string; parts?: number[]; text?: string },
            i: number,
          ) => (
            <p key={i}>
              {item.parts && <Monster parts={item.parts} />}
              {item.title} {item.text}
            </p>
          ),
        )}
        {host && (
          <>
            <button className="primary" onClick={() => send("retry_game")}>
              Ещё раз
            </button>
            {menu}
          </>
        )}
        {s.control && menu}
      </section>
    );
  }
  if (s.phase === "PAUSED")
    return (
      <section className="center stack">
        <Pause size={70} />
        <h1>{u.reason}</h1>
        <p>Время остановлено · {seconds} с</p>
        {admin && (
          <>
            <button className="primary" onClick={() => send("resume")}>
              Продолжить
            </button>
            <button
              onClick={() =>
                confirm("Завершить раунд без штрафа?") &&
                send("abort_round", { confirmed: true })
              }
            >
              Завершить раунд
            </button>
            <button
              onClick={() =>
                confirm("Выйти из раунда?") &&
                send("return_lobby", { confirmed: true })
              }
            >
              Главное меню
            </button>
          </>
        )}
      </section>
    );
  return (
    <section
      data-game={id}
      className="stack play"
      data-step={b.number}
      data-stage={b.stage}
    >
      <div className="row spread">
        <strong>
          {g.title} {b.total > 1 && b.number + "/" + b.total}
        </strong>
        <span className="pill">{seconds} с</span>
        {id !== "quiz" && b.target > 0 && (
          <span>
            {b.score} / {b.target}
          </span>
        )}
        {admin ? (
          <button aria-label="Пауза" onClick={() => send("pause")}>
            <Pause size={19} />
            {u.requested ? " Нужна пауза" : ""}
          </button>
        ) : (
          !tv && (
            <button onClick={() => send("request_pause")}>
              Попросить паузу
            </button>
          )
        )}
      </div>
      {host &&
        id === "treasure" &&
        b.stage === "active" &&
        b.score >= b.target &&
        !u.settings.competitive && (
          <button
            onClick={() =>
              confirm("Завершить экспедицию?") &&
              send("treasure_finish", { confirmed: true })
            }
          >
            Завершить экспедицию
          </button>
        )}
      {!tv && me?.status !== "active" ? (
        <h2>Отдыхаю. Присоединюсь в следующем раунде</h2>
      ) : (
        <Game s={s} send={send} />
      )}
    </section>
  );
}
function App() {
  const { snap: s, info, join, online, error, token, send, offset } = useRoom();
  const [now, setNow] = useState(Date.now()),
    [sound, setSound] = useState(false);
  const phase = s?.phase,
    stage = s?.public.board.stage,
    score = s?.public.board.score;
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 200);
    return () => clearInterval(timer);
  }, []);
  const cipherCells =
    s?.public.board.openedSymbols?.filter((x: number | null) => x !== null)
      .length ?? 0;
  const quizQuestion = s?.public.board.questionId;
  const quizCorrect = s?.public.board.correct;
  const quizAnswers = s?.public.board.teamAnswers;
  const cipherLock = s?.public.board.lockIndex;
  const cipherSuccess = s?.public.board.success;
  const gameId = s?.public.gameId,
    roundId = s?.roundId;
  const previousCipher = useRef({
    roundId,
    phase,
    stage,
    cipherCells,
    cipherLock,
    quizQuestion,
    online,
  });
  useEffect(() => {
    const previous = previousCipher.current;
    previousCipher.current = {
      roundId,
      phase,
      stage,
      cipherCells,
      cipherLock,
      quizQuestion:
        quizQuestion ??
        (previous.roundId === roundId ? previous.quizQuestion : undefined),
      online,
    };
    if (gameId === "quiz") {
      if (
        !tv ||
        !sound ||
        !online ||
        !previous.online ||
        previous.roundId !== roundId
      )
        return;
      if (phase === "RESULTS" && previous.phase !== "RESULTS") effect(770);
      else if (
        phase === "PLAYING" &&
        stage === "active" &&
        quizQuestion !== previous.quizQuestion
      )
        effect(380);
      else if (
        phase === "PLAYING" &&
        stage === "reveal" &&
        previous.phase === "PLAYING" &&
        previous.stage !== "reveal" &&
        Object.values(quizAnswers || {}).includes(String(quizCorrect))
      )
        effect(610);
      return;
    }
    if (gameId === "clues") {
      if (
        !tv ||
        !sound ||
        !online ||
        !previous.online ||
        previous.roundId !== roundId
      )
        return;
      if (phase === "RESULTS" && previous.phase !== "RESULTS") effect(770);
      else if (
        phase === "PLAYING" &&
        previous.phase === "PLAYING" &&
        stage === "reveal" &&
        previous.stage !== "reveal"
      )
        effect(cipherSuccess ? 610 : 380);
      return;
    }
    if (gameId === "cipher") {
      if (
        !tv ||
        !sound ||
        !online ||
        !previous.online ||
        previous.roundId !== roundId
      )
        return;
      if (phase === "RESULTS" && previous.phase !== "RESULTS") effect(770);
      else if (phase === "PLAYING" && previous.phase === "PLAYING") {
        if (stage === "reveal" && previous.stage !== "reveal" && cipherSuccess)
          effect(610);
        else if (
          cipherLock === previous.cipherLock &&
          cipherCells > previous.cipherCells
        )
          effect(490);
      }
      return;
    }
    if (tv && sound && online)
      effect(
        phase === "COUNTDOWN"
          ? 300
          : phase === "RESULTS"
            ? 770
            : phase === "PAUSED"
              ? 190
              : stage === "reveal"
                ? 610
                : score
                  ? 490
                  : 380,
      );
  }, [
    phase,
    stage,
    score,
    sound,
    online,
    gameId,
    roundId,
    cipherCells,
    cipherLock,
    cipherSuccess,
    quizQuestion,
    quizCorrect,
    quizAnswers,
  ]);
  const u = s?.public,
    me = u?.players.find((p) => p.id === s?.me);
  return (
    <main
      className={[
        tv ? "tv" : "phone",
        u?.settings.winter ? "winter" : "",
        u?.settings.reduced ? "still" : "",
      ].join(" ")}
    >
      {error && <div role="alert">{error}</div>}
      {!info ? (
        <p>Подключаемся…</p>
      ) : !token && !tv ? (
        <Join info={info} join={join} />
      ) : !s ? (
        <p>Входим в комнату…</p>
      ) : (
        <>
          <header>
            {tv ? (
              <>
                <Logo />
                <span>
                  Раунды · {u?.rounds}　★ {u?.achievements}
                </span>
                <button
                  aria-label="Звук"
                  onClick={async () => {
                    if (sound) {
                      setSound(false);
                      return;
                    }
                    audio ??= new AudioContext();
                    try {
                      await audio.resume();
                      setSound(audio.state === "running");
                    } catch {
                      setSound(false);
                    }
                  }}
                >
                  {sound ? <Volume2 /> : <VolumeX />}
                  {sound ? "Без звука" : "Включить звук"}
                </button>
              </>
            ) : (
              <>
                <span className="row">
                  {me && <Avatar n={me.avatar} />}
                  {me?.name}
                  {me?.id === u?.host ? " ★" : ""}
                </span>
                <small>
                  {info.code} · {online ? "В сети" : "Связь…"}
                </small>
                {me?.status !== "active" && (
                  <button
                    className="quiet"
                    onClick={() =>
                      confirm("Покинуть комнату?") && send("leave")
                    }
                  >
                    Выйти
                  </button>
                )}
              </>
            )}
          </header>
          {!online && <div role="alert">Восстанавливаем соединение…</div>}
          {phase === "LOBBY" || phase === "GAME_SELECTION" ? (
            <Lobby s={s} send={send} info={info} />
          ) : (
            <Round
              s={s}
              info={info}
              send={send}
              seconds={Math.max(
                0,
                Math.ceil(
                  (s.deadlineMs -
                    (phase === "PAUSED"
                      ? s.serverTimeMs
                      : now + offset.current)) /
                    1000,
                ),
              )}
            />
          )}
        </>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
