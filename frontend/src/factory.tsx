import { useId } from "react";
import {
  ArrowRight,
  Box,
  Cloud,
  Cog,
  House,
  Moon,
  Nut,
  PackageOpen,
  Paintbrush,
  Route,
  Sparkles,
  Waves,
  Sun,
  TreePine,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { tv, type Send, type Snapshot } from "./network";
import "./factory.css";

type Order = { key: string; parts: string[] };
type Task = {
  key: string;
  station: number;
  version: number;
  targetOption: string;
  options: string[];
  hint: boolean;
  retry: boolean;
};
const stations = [
  "Сборка",
  "Покраска",
  "Упаковка",
  "Сортировка",
  "Запас деталей",
];
const emblems = [Wrench, Paintbrush, PackageOpen, Route, Cog];
const labels: Record<string, LucideIcon> = {
  Домик: House,
  Ёлка: TreePine,
  Луна: Moon,
  Солнце: Sun,
  Облако: Cloud,
  Винт: Nut,
  Шестерёнка: Cog,
  Пружина: Waves,
};
const cartons: Record<string, string> = {
  Квадрат: "M12 12H88V88H12Z",
  Круг: "M50 8a42 42 0 1 1 0 84a42 42 0 1 1 0-84Z",
  Звезда: "M50 4L65 32L96 38L74 60L78 91L50 77L22 91L26 60L4 38L35 32Z",
  Сердце: "M50 90Q2 58 8 31Q15 0 50 21Q85 0 92 31Q98 58 50 90Z",
  Ромб: "M50 4L96 50L50 96L4 50Z",
};
const fabrics: Record<string, [string, string]> = {
  Синий: ["#478bff", "M0 16L16 0M-4 4L4-4M12 20L20 12"],
  Красный: ["#ed585c", "M8 6a2 2 0 1 0 .1 0Z"],
  Зелёный: ["#16a674", "M0 8Q4 2 8 8T16 8"],
  Жёлтый: ["#ffbd27", "M8 0V16M0 8H16"],
  Сиреневый: ["#ad63fa", "M8 2L10 6L14 8L10 10L8 14L6 10L2 8L6 6Z"],
};
function Product({ parts }: { parts: string[] }) {
  const id = useId();
  const [shape, paint, carton, mark] = parts;
  const [color, path] = fabrics[paint?.split(" ")[0]] || ["#ffdfaa", ""];
  const Marker = labels[mark];
  const ink = "#102637";
  const swatch = paint ? "url(#" + id + ")" : color;
  const character = shape === "Робот";
  return (
    <svg
      viewBox="0 0 100 100"
      aria-hidden="true"
      stroke={ink}
      strokeWidth={4}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <defs>
        <pattern id={id} width="16" height="16" patternUnits="userSpaceOnUse">
          <rect width="16" height="16" fill={color} stroke="none" />
          <path d={path} fill="none" stroke="#fff4d9" strokeWidth="2.5" />
        </pattern>
      </defs>
      {!parts.length && (
        <g>
          <rect x="17" y="12" width="66" height="76" rx="8" fill="#ffffdd" />
          <rect x="35" y="7" width="30" height="14" rx="4" fill="#ffae4d" />
          <path d="M30 37h40M30 51h25M30 65h33" stroke="#19777f" />
        </g>
      )}
      {carton && <path d={cartons[carton]} fill="#ffa959" strokeWidth={6} />}
      {!shape && paint && <circle cx="50" cy="50" r="42" fill={swatch} />}
      {shape && (
        <g
          transform={carton ? "translate(22 22) scale(.56)" : ""}
          fill={swatch}
        >
          {shape === "Заяц" && (
            <>
              <rect x="22" y="3" width="21" height="51" rx="11" />
              <rect x="57" y="3" width="21" height="51" rx="11" />
            </>
          )}
          {shape === "Кот" && <path d="M12 58L11 12L45 36H55L89 12L88 58Z" />}
          {shape === "Мишка" && (
            <>
              <circle cx="25" cy="31" r="18" />
              <circle cx="75" cy="31" r="18" />
            </>
          )}
          {character && (
            <>
              <path d="M50 13V34" />
              <circle cx="50" cy="12" r="8" fill="#ff8f5e" />
              <rect x="4" y="45" width="92" height="23" rx="5" fill="#a4daf7" />
            </>
          )}
          <rect x="11" y="25" width="78" height="64" rx={character ? 14 : 32} />
          <rect
            x="20"
            y="40"
            width="60"
            height="38"
            rx={character ? 10 : 19}
            fill="#fff1d2"
            stroke="none"
          />
          <g fill={ink}>
            <circle cx="35" cy="54" r="3" />
            <circle cx="65" cy="54" r="3" />
          </g>
          {shape === "Утёнок" ? (
            <ellipse cx="50" cy="67" rx="17" ry="7" fill="#ff9e38" />
          ) : (
            <path d="M43 65Q50 73 57 65" fill="none" />
          )}
        </g>
      )}
      {Marker && (
        <g>
          <circle cx="77" cy="75" r="20" fill="#7ef6d4" />
          <Marker x={65} y={63} size={24} strokeWidth={2.6} color={ink} />
        </g>
      )}
    </svg>
  );
}

function Option({ kind, name }: { kind: number; name: string }) {
  const Label = labels[name];
  if (Label) return <Label aria-hidden="true" />;
  const parts = ["", "", ""];
  parts[kind] = name;
  return <Product parts={parts} />;
}

export function Factory({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private;
  const finished: Order[] = b.finished;
  const showcase = b.stage === "reveal";
  if (tv || showcase)
    return (
      <div className={"factory-floor" + (showcase ? " factory-finale" : "")}>
        <div className="factory-summary">
          <span>
            <Box /> Склад · {b.score}
          </span>
          <span>
            <Sparkles /> Качество +{b.reserveBonus}
          </span>
        </div>
        {showcase ? (
          <h2>{b.score >= b.target ? "Заказ выполнен!" : "Смена завершена"}</h2>
        ) : (
          <div className="factory-line">
            {(b.stageOrders as Order[][]).map((orders, i) => {
              const Sign = emblems[i];
              return (
                <section key={i}>
                  <strong>
                    <Sign />
                    {stations[i]}
                  </strong>
                  <div className="factory-work">
                    {orders.slice(0, 2).map((o) => (
                      <div key={o.key} className="factory-box">
                        <Product parts={o.parts} />
                        <small>№ {o.key}</small>
                      </div>
                    ))}
                    {!orders.length && <span>Запас деталей</span>}
                  </div>
                  <div className="factory-belt">
                    <ArrowRight />
                  </div>
                  <div
                    className="factory-meter"
                    aria-label={"В очереди " + orders.length}
                  >
                    {Array.from({ length: 6 }, (_, j) => (
                      <i
                        key={j}
                        className={j < orders.length ? "factory-full" : ""}
                      />
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        )}
        <div className="factory-stock">
          {finished.length ? (
            finished.map((o) => (
              <div key={o.key} className="factory-shipped">
                <Product parts={o.parts} />
              </div>
            ))
          ) : (
            <p>Здесь появятся готовые игрушки</p>
          )}
        </div>
      </div>
    );
  const task: Task | null = v.currentTask;
  if (!task)
    return (
      <div className="factory-idle">
        <Cog />
        <h2>Запас пополнен!</h2>
        <p>Новая деталь уже в пути</p>
      </div>
    );
  const reserve = task.station === 4;
  const Sign = emblems[task.station];
  return (
    <section className="factory-task" data-task={task.key + "-" + task.version}>
      <div className="factory-ticket">
        <strong>
          <Sign />
          {stations[task.station]}
        </strong>
        {!reserve && <span>№ {task.key}</span>}
      </div>
      <div className="factory-sample">
        <Option kind={task.station} name={task.targetOption} />
        <div>
          <small>{reserve ? "Найди пару" : "Нужно выбрать"}</small>
          <div className="factory-target">{task.targetOption}</div>
        </div>
      </div>
      <div className="factory-options">
        {task.options.map((value) => (
          <button
            key={value}
            className={
              "factory-pick" +
              (task.hint && task.targetOption === value ? " factory-hint" : "")
            }
            onClick={() =>
              send(reserve ? "factory_reserve" : "factory_choose", {
                key: task.key,
                version: task.version,
                value,
              })
            }
          >
            <Option kind={task.station} name={value} />
            {value}
          </button>
        ))}
      </div>
      <div
        role="status"
        key={task.key + "-" + task.version}
        className={"factory-feedback" + (task.retry ? " factory-try" : "")}
      >
        {v.feedback}
      </div>
      {reserve && (
        <p>
          Общий запас · {b.reserveProgress}/3. Три совпадения дают +1 к
          качеству.
        </p>
      )}
    </section>
  );
}
