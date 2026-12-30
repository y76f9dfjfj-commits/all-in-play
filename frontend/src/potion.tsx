import { useEffect, useRef, useState } from "react";
import {
  Leaf,
  Cherry,
  Clover,
  Flower2,
  Hexagon,
  IceCreamCone,
  Diamond,
  Gem,
  Wind,
  Sparkles,
  Snowflake,
  Star,
  Droplet,
  Cloud,
  Sun,
  Rainbow,
  Check,
  FlaskConical,
  type LucideIcon,
} from "lucide-react";
import { type Send, type Snapshot, tv } from "./network";
import "./potion.css";

const items: Record<string, LucideIcon> = {
  Мята: Leaf,
  Ягода: Cherry,
  Клевер: Clover,
  Ромашка: Flower2,
  Янтарь: Hexagon,
  Ледышка: IceCreamCone,
  Алмаз: Diamond,
  Рубин: Gem,
  Пыльца: Wind,
  Искры: Sparkles,
  Снег: Snowflake,
  Звёзды: Star,
  Роса: Droplet,
  Туман: Cloud,
  Солнце: Sun,
  Радуга: Rainbow,
};
type Slot = { group: string; ingredient: string; filled: boolean };
type Kettle = {
  key: string;
  title: string;
  slots: Slot[];
  event: number;
  effect: string;
};
type Task = Slot & {
  key: string;
  version: number;
  index: number;
  hint: boolean;
};
type Pair = { choices: string[]; version: number };

function Ingredient({ name }: { name: string }) {
  const Icon = items[name];
  return (
    <>
      <Icon aria-hidden="true" />
      {name}
    </>
  );
}
function Brew({ pot }: { pot: Kettle }) {
  const initial = useRef(pot.event);
  const effect = pot.event === initial.current ? "idle" : pot.effect;
  const filled = pot.slots.filter((s) => s.filled).length;
  const grad = "brew" + pot.key;
  return (
    <article data-pot={pot.key}>
      <div className="potion-heading">
        <b>{pot.key}</b>
        <span className="potion-title">{pot.title}</span>
      </div>
      <svg
        className="potion-art"
        viewBox="0 0 320 210"
        role="img"
        aria-label={
          "Котёл " + pot.key + " · " + filled + " из " + pot.slots.length
        }
      >
        <defs>
          <linearGradient id={grad} x2="0.3" y2="1">
            <stop stopColor="#757aff" />
            <stop offset="1" stopColor="#251c58" />
          </linearGradient>
        </defs>
        <ellipse
          cx="160"
          cy="189"
          rx="114"
          ry="12"
          fill="#12112c"
          opacity=".55"
        />
        <g stroke="#9692f7" fill={"url(#" + grad + ")"} strokeWidth="5">
          <path d="M92 159l-10 30h25l12-21m109-9 10 30h-25l-12-21" />
          <circle cx="68" cy="134" r="20" />
          <circle cx="252" cy="134" r="20" />
          <path d="M72 92C25 197 132 182 160 185C186 182 295 197 248 92Z" />
          <ellipse cx="160" cy="93" rx="95" ry="20" fill="#3c295d" />
        </g>
        <ellipse cx="160" cy="97" rx="86" ry="13" fill="currentColor" />
        {[94, 224, 112, 205].map((x, i) => (
          <circle
            className="potion-foam"
            style={{ animationDelay: -i * 0.55 + "s" }}
            key={x}
            cx={x}
            cy={95}
            r={4 + i}
            fill="currentColor"
          />
        ))}
        <g key={pot.event} className={"potion-friend potion-" + effect}>
          <path
            d="M111 87Q126 73 123 56Q120 20 160 20Q200 20 197 56Q194 73 209 87Q160 109 111 87"
            fill="currentColor"
            stroke="#fff"
            strokeWidth="3"
          />
          <g fill="#28234c">
            <ellipse cx="145" cy="57" rx="5" ry="8" />
            <ellipse cx="175" cy="57" rx="5" ry="8" />
            <path d="M152 70Q160 85 168 70Z" />
          </g>
          <path
            d="M127 32L137 8 155 18 178 6 188 27Z"
            fill="#ffdd80"
            stroke="#f59b4d"
            strokeWidth="2"
          />
        </g>
        <text
          x="160"
          y="164"
          textAnchor="middle"
          fill="#fff"
          fontSize="40"
          fontWeight="900"
        >
          {pot.key}
        </text>
      </svg>
      <div className="potion-recipe">
        {pot.slots.map((slot, i) => (
          <span
            className={slot.filled ? "potion-filled" : ""}
            key={i}
            data-group={slot.group}
          >
            <Ingredient name={slot.ingredient} />
            {slot.filled && <Check aria-label="Готово" />}
          </span>
        ))}
      </div>
    </article>
  );
}

function SparkStation({ pair, send }: { pair: Pair; send: Send }) {
  const [first, select] = useState(-1);
  return (
    <section className="potion-sparks">
      <h2>Собери искру</h2>
      <p>Пока котлы полны, найди два одинаковых символа.</p>
      <div>
        {pair.choices.map((name, i) => (
          <button
            key={i}
            aria-pressed={first === i}
            onClick={() => {
              if (first === -1) select(i);
              else {
                if (first !== i)
                  send("potion_spark", {
                    version: pair.version,
                    index: first,
                    key: String(i),
                  });
                select(-1);
              }
            }}
          >
            <Ingredient name={name} />
          </button>
        ))}
      </div>
    </section>
  );
}

export function Potion({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private;
  const pots: Kettle[] = b.cauldrons;
  const pending: Task[] = v.pendingSlots || [];
  const [selection, setSelection] = useState<Task>();
  const current =
    pending.find(
      (t) =>
        t.key === selection?.key &&
        t.index === selection.index &&
        t.version === selection.version,
    ) ?? pending[0];
  const pair: Pair | undefined = v.optionalSparkTask;
  const lastSpark = useRef(pair?.version);
  const [cool, setCool] = useState(false);
  useEffect(() => {
    if (!pair) {
      lastSpark.current = undefined;
      setCool(false);
      return;
    }
    const awarded =
      lastSpark.current !== undefined && lastSpark.current !== pair.version;
    lastSpark.current = pair.version;
    if (awarded) {
      setCool(true);
      const id = setTimeout(() => setCool(false), 3000);
      return () => clearTimeout(id);
    }
  }, [pair?.version]);
  if (tv)
    return (
      <div className="potion-lab">
        <div className="row">
          <FlaskConical />{" "}
          <span className="potion-total">
            Зелья · {b.score} / {b.target}
          </span>
          <Sparkles /> Искры · {b.sparks}
        </div>
        <div className="potion-pots">
          {pots.map((pot) => (
            <Brew key={pot.key} pot={pot} />
          ))}
        </div>
      </div>
    );
  return (
    <div className="potion-phone">
      <div className="potion-heading">{v.assignedGroups.join(" · ")}</div>
      <div className="potion-pick">
        {pots.map((pot) => {
          const own = pending.filter((t) => t.key === pot.key);
          return (
            <section key={pot.key} data-pot={pot.key}>
              <strong>Котёл {pot.key}</strong>
              {own.length === 0 ? (
                <span>
                  <Check />
                  Готово
                </span>
              ) : (
                own.map((task) => (
                  <button
                    key={task.index}
                    data-group={task.group}
                    aria-pressed={task === current}
                    onClick={() => setSelection(task)}
                  >
                    <Ingredient name={task.ingredient} />
                  </button>
                ))
              )}
            </section>
          );
        })}
      </div>
      {current && (
        <section>
          <div className="potion-heading">
            <b>{current.key}</b> Добавь{" "}
            <strong className="potion-target">{current.ingredient}</strong>
          </div>
          <div className="potion-options" data-group={current.group}>
            {v.allowedIngredients[current.group].map((value: string) => (
              <button
                key={value}
                className={
                  current.hint && current.ingredient === value ? "selected" : ""
                }
                onClick={() =>
                  send("potion_add", {
                    value,
                    key: current.key,
                    index: current.index,
                    version: current.version,
                  })
                }
              >
                <Ingredient name={value} />
              </button>
            ))}
          </div>
        </section>
      )}
      {pair &&
        (cool ? (
          <p>Искра загорается…</p>
        ) : (
          <SparkStation key={pair.version} pair={pair} send={send} />
        ))}
      <p aria-live="polite">
        {v.feedback || "Выбери котёл и добавь нужный ингредиент"}
      </p>
    </div>
  );
}
