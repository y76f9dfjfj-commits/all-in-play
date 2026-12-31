import { useEffect, useState } from "react";
import { tv, type Snapshot, type Send } from "./network";
import "./witnesses.css";

const colors: Record<string, string> = {
  красный: "#dc3545",
  синий: "#246bd6",
  зелёный: "#20834b",
  жёлтый: "#f4c430",
};
const items: Record<string, string> = {
  колокольчик: "🔔",
  книга: "📕",
  чашка: "☕",
  звезда: "⭐",
  фонарь: "🏮",
  шар: "🔵",
  конфета: "🍬",
  снежинка: "❄️",
  ключ: "🔑",
  яблоко: "🍎",
  барабан: "🥁",
  зонт: "☂️",
  часы: "🕰️",
  бантик: "🎀",
  носок: "🧦",
  шапка: "🎩",
  письмо: "✉️",
  игрушка: "🧸",
  пряник: "🍪",
  корзина: "🧺",
};
type Scene = {
  background: number;
  gifts: number | null;
  candles: number | null;
  scarves: (string | null)[];
  place: string | null;
  items: (string | null)[];
  decorations: string[];
};
type Detail = {
  id: string;
  text: string;
  selected: string;
  correct: string;
  match: boolean;
};
type Question = {
  id: string;
  text: string;
  selectedId?: string;
  options: { id: string; text: string }[];
};
type Highlight = "gifts" | "candles" | "scarf" | "rightScarf" | "tree" | "item";
function Unknown({
  x,
  y,
  label = "",
}: {
  x: number;
  y: number;
  label?: string;
}) {
  return (
    <text
      x={x}
      y={y}
      textAnchor="middle"
      className="witness-label"
      aria-label="Не помню"
    >
      {label ? `${label}: ?` : "?"}
    </text>
  );
}
function Picture({
  scene: s,
  highlight,
}: {
  scene: Scene;
  highlight?: Highlight;
}) {
  const tree =
    s.place === null
      ? null
      : (
          { слева: 125, справа: 875, "в центре": 500, "у окна": 710 } as Record<
            string,
            number
          >
        )[s.place];
  const regions: Record<Highlight, [number, number, number, number, string]> = {
    gifts: [35, 465, 260, 80, "подарки"],
    candles: [685, 440, 240, 105, "свечи"],
    scarf: [246, 310, 108, 78, "левый шарф"],
    rightScarf: [646, 310, 108, 78, "правый шарф"],
    tree: [(tree ?? 500) - 95, 70, 190, 255, "ёлка"],
    item: [465, 350, 70, 65, "предмет среднего персонажа"],
  };
  const region = highlight ? regions[highlight] : undefined;
  return (
    <svg
      className="witness-picture"
      viewBox="0 0 1000 560"
      role="img"
      aria-label="Праздничная сценка"
    >
      <rect
        width="1000"
        height="560"
        fill={["#e9c9ad", "#c5dce9", "#d7c6e8", "#c9e2c7"][s.background]}
      />
      <rect y="410" width="1000" height="150" fill="#93694e" />
      <rect
        x="650"
        y="30"
        width="150"
        height="125"
        rx="8"
        fill="#263e68"
        stroke="#fff"
        strokeWidth="9"
      />
      <path d="M725 30V155M650 92H800" stroke="white" strokeWidth="5" />
      {tree == null ? (
        <Unknown x={500} y={180} label="Ёлка" />
      ) : (
        <g transform={`translate(${tree} 180)`}>
          <rect x="-10" y="95" width="20" height="40" fill="#75452b" />
          <path d="M0 -100L-65 0H-40L-85 95H85L40 0H65Z" fill="#22694d" />
          <text y="-85" textAnchor="middle" fontSize="42">
            ⭐
          </text>
        </g>
      )}
      {s.decorations.map((item, i) => (
        <text key={i} x={35 + i * 92} y="52" fontSize="38">
          {items[item]}
        </text>
      ))}
      {s.scarves.map((color, i) => (
        <g key={i} transform={`translate(${300 + i * 200} 335)`}>
          <rect
            x="-48"
            y="-8"
            width="96"
            height="105"
            rx="30"
            fill={["#4a577b", "#795779", "#416f70"][i]}
          />
          <circle cy="-50" r="39" fill="#f5d4ae" />
          <circle cx="-13" cy="-55" r="4" />
          <circle cx="13" cy="-55" r="4" />
          <path
            d="M-12 -37Q0 -25 12 -37"
            fill="none"
            stroke="#633"
            strokeWidth="3"
          />
          <rect
            x="-44"
            y="-15"
            width="88"
            height="23"
            rx="6"
            fill={color === null ? "#aaa" : colors[color]}
          />
          <rect
            x="20"
            y="0"
            width="19"
            height="43"
            fill={color === null ? "#aaa" : colors[color]}
          />
          {s.items[i] === null ? (
            <Unknown x={0} y={65} />
          ) : (
            <text x="-23" y="65" fontSize="45">
              {items[s.items[i]]}
            </text>
          )}
          {color === null ? (
            <Unknown x={0} y={105} />
          ) : (
            <text y="105" textAnchor="middle" className="witness-label">
              {color}
            </text>
          )}
        </g>
      ))}
      {s.gifts === null ? (
        <Unknown x={165} y={515} label="Подарки" />
      ) : (
        Array.from({ length: s.gifts }, (_, i) => (
          <g key={i} transform={`translate(${45 + i * 65} 480)`}>
            <rect width="52" height="55" rx="4" fill="#d64a60" />
            <path d="M26 0V55M0 25H52" stroke="#ffd76b" strokeWidth="9" />
          </g>
        ))
      )}
      {s.candles === null ? (
        <Unknown x={805} y={515} label="Свечи" />
      ) : (
        Array.from({ length: s.candles }, (_, i) => (
          <g key={i} transform={`translate(${700 + i * 65} 475)`}>
            <rect width="25" height="60" rx="4" fill="#fff4d8" />
            <ellipse cx="12" cy="-12" rx="9" ry="15" fill="#ff9e35" />
          </g>
        ))
      )}
      {region && (
        <rect
          x={region[0]}
          y={region[1]}
          width={region[2]}
          height={region[3]}
          rx="12"
          fill="none"
          stroke="#ffb347"
          strokeWidth="8"
          aria-label={`Расхождение: ${region[4]}`}
        />
      )}
    </svg>
  );
}
function reconstructed(scene: Scene, details: Detail[], level: number): Scene {
  const s: Scene = {
    ...scene,
    scarves: [...scene.scarves],
    items: [...scene.items],
  };
  for (const d of details) {
    const v = d.selected === "unknown" ? null : d.selected;
    if (d.id === "gifts" || d.id === "candles")
      s[d.id] = v === null ? null : Number(v);
    else if (d.id === "scarf") s.scarves[0] = v;
    else if (level === 0) s.scarves[2] = v;
    else if (level === 1) s.place = v;
    else s.items[1] = v;
  }
  return s;
}
export function Witnesses({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private;
  const [index, setIndex] = useState(0);
  useEffect(() => {
    if (b.stage !== "reveal") return;
    const timer = setInterval(() => setIndex((i) => i + 1), 1800);
    return () => clearInterval(timer);
  }, [b.stage]);
  if (b.stage === "ready")
    return (
      <div className="center scene">
        <h1>Приготовьтесь!</h1>
        <p>Смотрите на общий экран</p>
      </div>
    );
  if (b.stage === "observe")
    return tv ? (
      <Picture scene={b.scene} />
    ) : (
      <div className="center scene">
        <h1>Смотрите на телевизор</h1>
        <p>Запоминайте детали!</p>
      </div>
    );
  if (b.stage === "reveal") {
    const details = b.details as Detail[];
    const d = details[Math.min(index, details.length - 1)];
    const highlight: Highlight | undefined =
      !d || d.match || d.selected === "unknown"
        ? undefined
        : d.id === "detail"
          ? (["rightScarf", "tree", "item"] as const)[s.public.settings.level]
          : (d.id as Highlight);
    return tv ? (
      <div className="stack">
        <div className="witness-compare">
          <div>
            <h2>По показаниям</h2>
            <Picture
              scene={reconstructed(b.scene, details, s.public.settings.level)}
              highlight={highlight}
            />
          </div>
          <div>
            <h2>Оригинал</h2>
            <Picture scene={b.scene} highlight={highlight} />
          </div>
        </div>
        <p className="witness-feedback">
          {d && d.selected !== "unknown"
            ? `${d.text} — ${d.match ? "Совпало!" : `Верный ответ: ${d.correct}`}`
            : "\u00a0"}
        </p>
        <p>Совпадений: {details.filter((x) => x.match).length} / 4</p>
      </div>
    ) : (
      <div className="center scene">
        <h2>Смотрим результаты на ТВ</h2>
      </div>
    );
  }
  if (tv)
    return (
      <div className="center scene">
        <h1>Что вы запомнили?</h1>
        <p>Подтверждено: {b.ready.length}</p>
      </div>
    );
  const questions = (v.questions ?? []) as Question[];
  return (
    <div className="stack">
      {questions.map((q) => (
        <div key={q.id}>
          <h2>{q.text}</h2>
          <div className="grid">
            {q.options.map((o) => (
              <button
                key={o.id}
                disabled={v.confirmed}
                className={q.selectedId === o.id ? "selected" : ""}
                onClick={() =>
                  send("answer", { questionId: q.id, optionId: o.id })
                }
              >
                {o.text}
              </button>
            ))}
          </div>
        </div>
      ))}
      <button
        className="primary"
        disabled={
          !questions.length ||
          (!v.confirmed && !questions.every((q) => q.selectedId))
        }
        onClick={() => send(v.confirmed ? "reopen" : "confirm")}
      >
        {v.confirmed ? "Изменить" : "Подтвердить"}
      </button>
    </div>
  );
}
