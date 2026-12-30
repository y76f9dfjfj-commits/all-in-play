import { useEffect, useRef, useState } from "react";
import {
  Anchor,
  Compass,
  Crown,
  Fish,
  Gem,
  Gift,
  MapPin,
  Shell,
  Sun,
  Tent,
  TreePalm,
  Waves,
  type LucideIcon,
} from "lucide-react";
import { tv, type Send, type Snapshot } from "./network";
import "./treasure.css";

const marks: Record<string, [LucideIcon, string]> = {
  anchor: [Anchor, "Якорь"],
  shell: [Shell, "Ракушка"],
  sun: [Sun, "Солнце"],
  palm: [TreePalm, "Пальма"],
  fish: [Fish, "Рыба"],
  wave: [Waves, "Волна"],
};
const descriptions: Record<string, string> = {
  camp: "Лагерь",
  coin: "Монета",
  gem: "Кристалл",
  relic: "Артефакт",
  compass: "Компас",
  gift: "Подарок",
  knot: "Морской узел",
  sock: "Носок",
  closed: "Открыть",
  hint: "Здесь сокровище",
};
const valuables = ["coin", "gem", "relic"];
type Puzzle = {
  kind: string;
  options: string[];
  target: string;
  version: number;
};
type Board = {
  side: number;
  sectorLabels: string[];
  revealedMap: Record<string, string[]>;
  points: Record<string, number>;
  stage: string;
  collection: Record<string, number>;
  gift: { id: number; source: string; recipient: string } | null;
  score: number;
  target: number;
};

function Tile({ kind }: { kind: string }) {
  const common = { size: "72%", strokeWidth: 2.1 };
  if (kind === "closed") return <span aria-hidden="true">?</span>;
  if (kind === "camp") return <Tent {...common} fill="#f3a05b" />;
  if (kind === "gift") return <Gift {...common} fill="#ff927f" />;
  if (kind === "gem") return <Gem {...common} fill="#55e2ff" />;
  if (kind === "relic") return <Crown {...common} fill="#ffb745" />;
  if (kind === "hint") return <MapPin {...common} fill="#fff1a7" />;
  if (kind === "compass") return <Compass {...common} fill="#f7fcfc" />;
  return (
    <svg
      viewBox="0 0 40 40"
      width="72%"
      height="72%"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinejoin="round"
    >
      {kind === "coin" ? (
        <>
          <circle cx={20} cy={20} r={17} fill="#e88e25" />
          <circle cx={20} cy={18} r={15} fill="#ffdc49" />
          <path d="M20 8l7 10-7 9-7-9Z" fill="#fff6ae" />
        </>
      ) : kind === "sock" ? (
        <>
          <path
            d="M16 5h16v19Q32 37 18 37H9a6 6 0 0 1 0-12h6Z"
            fill="#ff819a"
          />
          <path d="M14 4h20v7H14ZM11 25v12" fill="#fff4dd" />
        </>
      ) : (
        <path
          d="M4 13c10 2 10 18 23 18S40 9 27 9 11 31 16 31C4 31-2 9 13 9q13 0 23 19"
          fill="none"
          strokeWidth="4"
        />
      )}
    </svg>
  );
}

function Islands({ s, b }: { s: Snapshot; b: Board }) {
  const keys = b.sectorLabels,
    cols = keys.length === 4 ? 2 : keys.length;
  const gift = b.gift;
  const initial = useRef(gift?.id);
  const source = gift ? keys.indexOf(gift.source) : 0,
    target = gift ? keys.indexOf(gift.recipient) : 0;
  function position(i: number) {
    return {
      left: (((i % cols) + 0.5) * 100) / cols + "%",
      top: ((Math.floor(i / cols) + 0.5) * 100 * cols) / keys.length + "%",
    };
  }
  return (
    <div className="tr-world">
      <svg
        className="tr-sea"
        viewBox="0 0 900 440"
        preserveAspectRatio="xMidYMid slice"
        aria-hidden="true"
      >
        <defs>
          <pattern
            id="tr-ripples"
            width="84"
            height="70"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M4 23q6 6 12 0t12 0M58 57q5 5 10 0t10 0"
              fill="none"
              stroke="#fff"
              strokeWidth="2"
              opacity=".13"
            />
          </pattern>
        </defs>
        <rect width="900" height="440" fill="url(#tr-ripples)" />
        <path
          d="M-20 240Q80 390 260 290T545 205 940 350"
          fill="none"
          stroke="#ffedac"
          strokeWidth="3"
          strokeDasharray="9 10"
          opacity=".4"
        />
        <g transform="translate(825 100)" fill="#b9ece2" opacity=".23">
          <circle r="41" stroke="currentColor" strokeWidth="3" fill="none" />
          <path d="M0-57L10-10 57 0 10 10 0 57 -10 10 -57 0 -10-10Z" />
        </g>
      </svg>
      <div className="tr-tally">
        {b.stage === "reveal" ? (
          <strong>Экспедиция завершена</strong>
        ) : (
          <strong>Общий сундук</strong>
        )}
        <progress
          aria-label="Прогресс экспедиции"
          value={Math.min(b.score, b.target)}
          max={b.target}
        />
        {valuables.map((k) => (
          <span key={k} aria-label={descriptions[k]}>
            <Tile kind={k} />
            {b.collection[k]}
          </span>
        ))}
      </div>
      <div
        className="tr-archipelago"
        data-count={keys.length}
        style={{ gridTemplateColumns: "repeat(" + cols + ",minmax(0,1fr))" }}
      >
        {keys.map((p, n) => (
          <section className="tr-sector" key={p}>
            <div className="tr-label">
              <span>{n + 1}</span>
              <strong>{s.public.players.find((u) => u.id === p)?.name}</strong>
              {p in b.points && <b>{b.points[p]} б.</b>}
            </div>
            <div
              className="tr-sector-grid"
              style={{ gridTemplateColumns: "repeat(" + b.side + ",1fr)" }}
            >
              {b.revealedMap[p].map((kind, i) => (
                <div key={i} title={descriptions[kind]} data-kind={kind}>
                  <Tile kind={kind} />
                </div>
              ))}
            </div>
          </section>
        ))}
        {gift && initial.current !== gift.id && (
          <div
            className="tr-flight"
            key={gift.id}
            style={
              {
                ...position(target),
                "--tr-x": position(source).left,
                "--tr-y": position(source).top,
              } as React.CSSProperties
            }
          >
            <Gift fill="#ff927f" size={54} />
          </div>
        )}
      </div>
    </div>
  );
}

function PuzzlePanel({ task, send }: { task: Puzzle; send: Send }) {
  const [Target, title] = marks[task.target];
  return (
    <div className="tr-puzzle" data-target={task.target}>
      <strong>
        {task.kind === "knot"
          ? "Морской узел · +1 очко"
          : "Компас команды · +1 ход"}
      </strong>
      <div className="row">
        Найди такой знак <Target aria-label={title} size={38} />
      </div>
      <div className="row">
        {task.options.map((value) => {
          const [Icon, name] = marks[value];
          return (
            <button
              key={value}
              aria-label={name}
              data-mark={value}
              onClick={() =>
                send("treasure_solve_bonus", { version: task.version, value })
              }
            >
              <Icon size={34} />
            </button>
          );
        })}
      </div>
    </div>
  );
}

export function Treasure({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board as Board;
  const { ownCells, budget, puzzle, feedback, cooldown } = s.private;
  const [waiting, setWaiting] = useState(false);
  useEffect(() => {
    if (waiting) {
      const timer = setTimeout(() => setWaiting(false), cooldown + 30);
      return () => clearTimeout(timer);
    }
  }, [waiting, cooldown]);
  if (tv) return <Islands s={s} b={b} />;
  const done = b.stage === "reveal";
  return (
    <div className="tr-hand">
      <div className="row spread">
        <strong>Остров {b.sectorLabels.indexOf(s.me) + 1}</strong>
        {s.me in b.points && <span>{b.points[s.me]} б.</span>}
        <strong>Ходы · {budget}</strong>
      </div>
      {done ? (
        <h2>Острова исследованы!</h2>
      ) : puzzle ? (
        <PuzzlePanel task={puzzle} send={send} />
      ) : null}
      <p aria-live="polite">
        {!budget && !puzzle
          ? "Твой маршрут пройден! Следи за подарками."
          : feedback}
      </p>
      <div
        className="tr-sector-grid"
        style={{ gridTemplateColumns: "repeat(" + b.side + ",minmax(0,1fr))" }}
      >
        {ownCells.map((kind: string, index: number) => (
          <button
            type="button"
            key={index}
            data-kind={kind}
            data-hint={kind === "hint"}
            aria-label={descriptions[kind] + " · " + (index + 1)}
            disabled={
              done ||
              waiting ||
              !!puzzle ||
              !budget ||
              !["closed", "hint"].includes(kind)
            }
            onClick={() => {
              setWaiting(true);
              send("treasure_open", { index });
            }}
          >
            <Tile kind={kind} />
          </button>
        ))}
      </div>
      <div className="row">
        <MapPin size={20} color="#ffe299" />
        Здесь точно есть сокровище
      </div>
      <div className="tr-values">
        {valuables.map((kind, i) => (
          <span key={kind}>
            <Tile kind={kind} />+{i + 1}
          </span>
        ))}
      </div>
    </div>
  );
}
