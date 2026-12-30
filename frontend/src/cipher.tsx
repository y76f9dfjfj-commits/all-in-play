import { LockKeyhole, LockKeyholeOpen } from "lucide-react";
import { tv, type Send, type Snapshot } from "./network";
import "./cipher.css";

type Mark = [number, number, number];
type Points = number[][];
type Puzzle = {
  id: string;
  type: "sequence" | "maze" | "shape" | "pattern";
  data: {
    row: Mark[];
    grid: Mark[];
    shape: Points;
    size: number;
    edges: Points;
    exits: number[];
  };
  options: { id: string; drawing: Mark | Points | number }[];
};
const instructions = {
  sequence: "Какая фигура продолжит ряд?",
  maze: "Пройди от стрелки по дорожке. Какой выход?",
  shape: "Найди ту же фигуру после поворота. Без отражения!",
  pattern: "Что поставить вместо вопроса?",
};

function MarkDrawing({ value }: { value: Mark }) {
  const [shape, stripe, dots] = value;
  return (
    <svg viewBox="0 0 64 76" aria-hidden="true">
      <g fill="#a7eedc" stroke="#eafff9" strokeWidth="2">
        {shape === 0 && <circle cx="32" cy="30" r="21" />}
        {shape === 1 && <rect x="11" y="9" width="42" height="42" rx="3" />}
        {shape === 2 && <path d="M32 5L58 52H6Z" />}
        {shape === 3 && <path d="M32 4L58 30 32 56 6 30Z" />}
      </g>
      {stripe === 1 && <path d="M20 30H44" stroke="#11192f" strokeWidth="6" />}
      {Array.from({ length: dots }, (_, i) => (
        <circle
          key={i}
          cx={32 + (i - (dots - 1) / 2) * 13}
          cy="68"
          r="4"
          fill="#fff"
        />
      ))}
    </svg>
  );
}
function ShapeDrawing({ points }: { points: Points }) {
  const width = Math.max(...points.map((p) => p[0])) + 1;
  const height = Math.max(...points.map((p) => p[1])) + 1;
  const size = Math.max(width, height) * 22 + 8;
  return (
    <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
      <g
        transform={`translate(${(size - width * 22) / 2} ${(size - height * 22) / 2})`}
      >
        {points.map(([x, y]) => (
          <rect
            key={`${x}-${y}`}
            x={x * 22}
            y={y * 22}
            width="21"
            height="21"
            rx="2"
            fill="#a7eedc"
            stroke="#fff"
          />
        ))}
      </g>
    </svg>
  );
}
function Maze({ data: { size, edges, exits } }: { data: Puzzle["data"] }) {
  const x = (n: number) => 38 + (n % size) * 30;
  const y = (n: number) => 20 + Math.floor(n / size) * 30;
  return (
    <svg
      className="cipher-maze"
      viewBox={`0 0 ${size * 30 + 70} ${size * 30 + 10}`}
      role="img"
      aria-label="Лабиринт: вход слева, выходы 1–4 справа"
    >
      <rect
        x="22"
        y="4"
        width={size * 30 + 2}
        height={size * 30 + 2}
        rx="5"
        fill="#0a1020"
      />
      <g stroke="#e0fff4" strokeWidth="10" strokeLinecap="round">
        {edges.map(([a, b]) => (
          <path key={`${a}-${b}`} d={`M${x(a)} ${y(a)}L${x(b)} ${y(b)}`} />
        ))}
        <path d="M12 20H38" />
        {exits.map((n) => (
          <path key={n} d={`M${x(n)} ${y(n)}h25`} />
        ))}
      </g>
      <path d="M2 12L12 20 2 28" fill="none" stroke="#ffcc64" strokeWidth="4" />
      {exits.map((n, i) => (
        <g key={n}>
          <circle cx={x(n) + 35} cy={y(n)} r="12" fill="#ffcc64" />
          <text
            x={x(n) + 35}
            y={y(n) + 6}
            textAnchor="middle"
            fill="#11192f"
            fontSize="17"
          >
            {i + 1}
          </text>
        </g>
      ))}
    </svg>
  );
}
export function CipherPuzzle({ puzzle }: { puzzle: Puzzle }) {
  if (puzzle.type === "maze") return <Maze data={puzzle.data} />;
  if (puzzle.type === "shape")
    return (
      <div className="cipher-reference">
        <ShapeDrawing points={puzzle.data.shape} />
      </div>
    );
  const values =
    puzzle.type === "sequence" ? puzzle.data.row : puzzle.data.grid;
  return (
    <div className={puzzle.type === "sequence" ? "cipher-row" : "cipher-grid"}>
      {values.map((value, i) => (
        <MarkDrawing key={i} value={value} />
      ))}
      <span className="cipher-missing">?</span>
    </div>
  );
}
export function Cipher({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private;
  const puzzle: Puzzle | null = v.puzzle;
  if (tv || b.stage === "reveal") {
    const Lock = b.success ? LockKeyholeOpen : LockKeyhole;
    return (
      <div className="center cipher-scene">
        <h2>
          Замок {b.lockIndex} из {b.lockTotal}
        </h2>
        <div className={`cipher-safe ${b.success ? "cipher-open" : ""}`}>
          <Lock size={100} />
          <div className="cipher-symbols">
            {b.openedSymbols.map((symbol: number | null, i: number) => (
              <span key={i} data-open={symbol !== null}>
                {symbol ?? "•"}
              </span>
            ))}
          </div>
        </div>
        <h2 aria-live="polite">
          {b.stage === "reveal"
            ? b.success
              ? "Замок открыт!"
              : "Замок остался закрыт"
            : "Каждая задача открывает символ"}
        </h2>
        <div className="row">
          {s.public.players
            .filter((p) => p.status === "active")
            .map((p) => (
              <span className="pill" key={p.id}>
                {p.name} ·{" "}
                {b.readyPlayerIds.includes(p.id) ? "✓ Готово" : "◇ Решает"}
                {!p.online && " · нет связи"}
              </span>
            ))}
        </div>
      </div>
    );
  }
  if (!puzzle)
    return (
      <div className="center stack">
        <h2>Твои ячейки открыты!</h2>
        <p>Подсказка уберёт один неверный вариант у друга.</p>
        <button
          className="primary cipher-help"
          disabled={!v.allowedActions.includes("send_hint")}
          onClick={() => send("send_hint")}
        >
          Помочь
        </button>
        {!v.allowedActions.includes("send_hint") && (
          <p>Сейчас подсказки не нужны. Поддержи друзей!</p>
        )}
      </div>
    );
  return (
    <div className="stack cipher-task" data-puzzle={puzzle.id}>
      <h2>{instructions[puzzle.type]}</h2>
      <small>Осталось ячеек: {v.cellsLeft}</small>
      <CipherPuzzle puzzle={puzzle} />
      <div className="grid cipher-options">
        {puzzle.options.map((o, i) => (
          <button
            key={o.id}
            aria-label={`Вариант ${i + 1}`}
            data-option={o.id}
            disabled={
              !v.allowedActions.includes("submit_answer") ||
              v.disabledOptions.includes(o.id)
            }
            onClick={() =>
              send("submit_answer", { puzzleId: puzzle.id, optionId: o.id })
            }
          >
            <span>
              {puzzle.type === "maze"
                ? "Выход " + (Number(o.drawing) + 1)
                : i + 1}
            </span>
            {puzzle.type === "shape" ? (
              <ShapeDrawing points={o.drawing as Points} />
            ) : (
              puzzle.type !== "maze" && (
                <MarkDrawing value={o.drawing as Mark} />
              )
            )}
            {v.disabledOptions.includes(o.id) && (
              <span aria-label="Убрано подсказкой">×</span>
            )}
          </button>
        ))}
      </div>
      <p role="status">
        {v.feedback ||
          (v.disabledOptions.length
            ? "Друзья убрали неверные варианты"
            : "Выбери один из четырёх вариантов")}
      </p>
    </div>
  );
}
