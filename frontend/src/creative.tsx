import { useState } from "react";
import {
  Star,
  Crown,
  HatGlasses,
  Flower,
  Orbit,
  BowArrow,
  PartyPopper,
  Antenna,
  Bean,
  Headphones,
  Newspaper,
  Drama,
} from "lucide-react";
import { hues, SymbolCard } from "./art";
import { tv, type Send, type Snapshot } from "./network";
import layers from "../../backend/content/creature.json";

const ink = "#262046";
const bodyShapes = [
  "M170 218 Q145 290 170 359 H342 Q367 290 342 218Z",
  "M200 212L125 365Q255 330 387 365L312 212Z",
  "M202 211L143 269L158 358H354L369 269L310 211Z",
  "M256 217C80 166 95 417 256 361C417 417 432 166 256 217Z",
  "M142 219H370Q363 395 256 363Q149 395 142 219Z",
  "M165 208H347V362H165Z",
  "M256 179Q388 248 334 372L256 348L178 372Q124 248 256 179Z",
  "M171 208L256 272L341 208L366 355H146Z",
  "M256 166L298 230L401 243L333 299L355 369L256 343L157 369L179 299L111 243L214 230Z",
  "M256 182Q345 184 345 295L382 355H130L167 295Q167 184 256 182Z",
];
const feet = [
  "M210 350l-22 16 44 14-44 14 44 14-22 25",
  "M211 350V421",
  "M210 350V402L135 433H234V403Z",
  "M180 350V393Q125 393 134 438H234V350",
  "M210 350V427M130 410Q119 449 235 429",
  "M204 350L179 413",
  "M206 350V408H149",
  "M212 350Q246 456 167 417T163 390",
  "M227 363L152 420H230Z",
  "M221 354L163 463",
];
export function Monster({
  parts,
  scene = 0,
  layer = -1,
  reactions = [],
}: {
  parts: number[];
  scene?: number;
  layer?: number;
  reactions?: string[];
}) {
  const [head, body, legs, hat] = parts,
    Deco = [
      Crown,
      HatGlasses,
      BowArrow,
      Antenna,
      Bean,
      Orbit,
      PartyPopper,
      Flower,
      Headphones,
      Star,
    ][hat];
  const show = (i: number) => layer < 0 || layer === i;
  return (
    <svg
      className={layer < 0 ? "monster motion" + scene : "detail"}
      viewBox={
        ["90 20 332 245", "90 165 332 230", "85 320 342 160", "183 0 146 108"][
          layer
        ] || "0 0 512 512"
      }
      stroke={ink}
      strokeWidth={8}
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <g className={reactions.includes("Прыжок") ? "bounce" : ""}>
        <g className={reactions.includes("Поклон") ? "bow" : ""}>
          {show(2) &&
            [0, 1].map((i) => (
              <g
                key={i}
                transform={i ? "translate(512 0) scale(-1 1)" : ""}
                fill={hues[legs % 8]}
              >
                <path
                  d={feet[legs]}
                  strokeWidth={legs === 0 ? 12 : 18}
                  fill={[2, 3, 8].includes(legs) ? hues[legs % 8] : "none"}
                />
                {[1, 5, 6].includes(legs) && (
                  <ellipse
                    cx="187"
                    cy="419"
                    rx={legs === 5 ? 49 : 37}
                    ry={legs === 1 ? 38 : 25}
                  />
                )}
                {legs === 6 &&
                  [171, 212].map((x) => (
                    <circle key={x} cx={x} cy="450" r="13" />
                  ))}
              </g>
            ))}
          {show(1) && (
            <g fill={hues[(body + 2) % 8]}>
              {body === 4 && (
                <circle cx="360" cy="275" r="45" fill="none" strokeWidth="21" />
              )}
              <path d={bodyShapes[body]} />
              {body === 2 ? (
                [265, 300, 335].map((y) => (
                  <path key={y} d={"M170 " + y + "h172"} />
                ))
              ) : (
                <circle
                  cx="256"
                  cy="292"
                  r={body === 6 ? 40 : 19}
                  fill="#fff5ce"
                />
              )}
            </g>
          )}
          {show(0) && (
            <g fill={hues[head % 8]}>
              {[0, 1, 6].includes(head) && (
                <path d="M142 158L135 43 219 96H293L377 43 370 158Z" />
              )}
              {[2, 4, 5, 7].includes(head) &&
                [174, 338].map((x) => (
                  <ellipse
                    key={x}
                    cx={x}
                    cy="102"
                    rx="39"
                    ry={head === 5 ? 86 : 44}
                  />
                ))}
              <rect
                x={head === 9 ? 108 : 134}
                width={head === 9 ? 296 : 244}
                y="78"
                height="164"
                rx={head === 3 ? 28 : 82}
              />
              {(head === 8 ? [190, 256, 322] : [201, 311]).map((x) => (
                <g key={x}>
                  <circle
                    cx={x}
                    cy="147"
                    r={head === 0 ? 44 : 27}
                    fill="white"
                  />
                  <circle cx={x} cy="150" r="11" fill={ink} />
                </g>
              ))}
              <path
                d={
                  head === 0
                    ? "M239 185H273L256 209Z"
                    : "M229 190Q256 218 283 190"
                }
                fill="#ff968f"
              />
            </g>
          )}
          {show(3) && (
            <g className={reactions.includes("Вертушка") ? "spin" : ""}>
              <Deco
                x={210}
                y={5}
                size={92}
                strokeWidth={2}
                color={ink}
                fill={hues[(hat + 3) % 8]}
              />
            </g>
          )}
        </g>
      </g>
      {reactions.includes("Снежинки") &&
        [80, 385, 40, 430].map((x, i) => (
          <Star
            key={x}
            x={x}
            y={i * 88}
            color="white"
            size={40}
            className="bounce"
          />
        ))}
    </svg>
  );
}
type Props = { s: Snapshot; send: Send };
export function Creative({ s, send }: Props) {
  const { gameId: id, board: b, players } = s.public,
    v = s.private,
    news = id === "news",
    item = b.item;
  const Art = news ? Newspaper : Drama;
  const reacts = !tv && (
    <div className="grid">
      {b.buttons.map((value: string) => (
        <button
          key={value}
          className={v.reaction === value ? "selected" : ""}
          onClick={() => send(id + "_react", { value })}
        >
          {value}
        </button>
      ))}
    </div>
  );
  if (item)
    return (
      <div className={"center stage theme" + b.theme}>
        {news ? (
          <>
            <small>Вечерние нелепости · Выпуск {b.number}</small>
            <Newspaper className="bounce" size={60} />
            <h1>{item.title}</h1>
            <h2>{item.text}</h2>
          </>
        ) : (
          <>
            <Monster
              parts={item.parts}
              scene={item.scene}
              reactions={b.reactions}
            />
            <h1>{item.title}</h1>
          </>
        )}
        {tv ? (
          <div className="row">
            {b.reactions.map((x: string, i: number) => (
              <span className="pill bounce" key={i}>
                {x}
              </span>
            ))}
          </div>
        ) : (
          reacts
        )}
      </div>
    );
  if (tv)
    return (
      <div className="center scene">
        <Art size={180} color="var(--accent)" />
        <h1>{news ? "Вечерние нелепости" : "Кто за ширмой?"}</h1>
        <h2>
          Готовы {b.ready.length} из{" "}
          {players.filter((p) => p.status === "active").length}
        </h2>
      </div>
    );
  return (
    <>
      {!v.confirmed &&
        Object.keys(v.choices).map((key) => (
          <section className="stack" key={key}>
            <h2>{key}</h2>
            <div className="grid">
              {v.choices[key].map((value: string) => {
                const layer = Object.keys(layers).indexOf(key);
                return (
                  <button
                    key={value}
                    className={
                      "part " + (v.selected[key] === value ? "selected" : "")
                    }
                    onClick={() => send(id + "_choose", { key, value })}
                  >
                    {!news && (
                      <Monster
                        parts={Array(4).fill(
                          Object.values(layers)[layer].indexOf(value),
                        )}
                        layer={layer}
                      />
                    )}
                    {value}
                  </button>
                );
              })}
            </div>
          </section>
        ))}
      <button
        className="primary"
        disabled={
          Object.keys(v.selected).length !== Object.keys(v.choices).length
        }
        onClick={() => send(id + (v.confirmed ? "_reopen" : "_confirm"))}
      >
        {v.confirmed ? "Изменить" : "Готово"}
      </button>
      {v.confirmed && reacts}
    </>
  );
}
export function Memory({ s, send }: Props) {
  const { board: b, players } = s.public,
    v = s.private;
  const [cell, choose] = useState(-1);
  const active = players.filter((p) => p.status === "active");
  const grid = {
    gridTemplateColumns: "repeat(" + b.columns + ",minmax(0,1fr))",
  };
  if (tv || b.answers)
    return (
      <div className="center">
        <h2>
          {b.preview
            ? "Запомните свои картинки"
            : b.answers
              ? "Вот как было"
              : b.hint
                ? "Вспоминаем вместе"
                : "Восстановите поле"}
        </h2>
        <div className="board" style={grid}>
          {b.owners.map((p: string, i: number) => {
            const n = active.findIndex((x) => x.id === p),
              name = b.preview?.[i] || b.answers?.[i] || b.hint?.[i];
            return (
              <div
                key={i}
                className={b.matches?.includes(i) ? "matched" : ""}
                style={{ borderColor: b.answers ? "transparent" : hues[n] }}
              >
                {!b.answers && (
                  <small style={{ color: hues[n] }}>{n + 1}</small>
                )}
                {name ? (
                  <SymbolCard name={name} />
                ) : b.filled.includes(i) ? (
                  "✓"
                ) : (
                  "?"
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  if (b.preview || b.hint)
    return (
      <div className="center scene">
        <h2>Смотри на общий экран</h2>
        <div className="count">{v.mark}</div>Запомни картинки со своим номером
      </div>
    );
  return (
    <>
      <h2>Твой номер · {v.mark}</h2>
      <div className="board" style={grid}>
        {b.owners.map((p: string, index: number) => (
          <button
            key={index}
            disabled={v.confirmed || p !== s.me}
            className={index === cell ? "selected" : ""}
            onClick={() => choose(index)}
          >
            {v.placed[index] ? (
              <SymbolCard name={v.placed[index]} />
            ) : p === s.me ? (
              v.mark
            ) : (
              "·"
            )}
          </button>
        ))}
      </div>
      {!v.confirmed && (
        <>
          <p>Нажми свою клетку, затем картинку</p>
          <div className="grid mini">
            {v.options.map((value: string) => (
              <button
                key={value}
                disabled={cell < 0 || Object.values(v.placed).includes(value)}
                onClick={() => send("memory_place", { index: cell, value })}
              >
                <SymbolCard name={value} />
              </button>
            ))}
          </div>
          <button
            disabled={!v.placed[cell]}
            onClick={() => send("memory_clear", { index: cell })}
          >
            Очистить клетку
          </button>
        </>
      )}
      <button
        className="primary"
        onClick={() => send(v.confirmed ? "memory_reopen" : "memory_lock")}
      >
        {v.confirmed ? "Изменить" : "Подтвердить"}
      </button>
      {!b.used && (
        <button
          disabled={b.votes.includes(s.me) || (!b.votes.length && v.confirmed)}
          onClick={() => send("memory_hint")}
        >
          Вспомнить · {b.votes.length}/2
        </button>
      )}
    </>
  );
}
export function Photo({ s, send }: Props) {
  const b = s.public.board,
    v = s.private,
    [x, y, z] = b.crop;
  if (tv || b.answer)
    return (
      <div className="center studio">
        <svg
          viewBox={[x * b.w, y * b.h, z * b.w, z * b.h].join(" ")}
          className="photo"
          key={b.file}
        >
          <defs>
            <clipPath id="crop">
              <rect x={x * b.w} y={y * b.h} width={z * b.w} height={z * b.h} />
            </clipPath>
          </defs>
          <image
            href={"/photos/" + b.file}
            width={b.w}
            height={b.h}
            clipPath="url(#crop)"
          />
        </svg>
        <h2>
          {b.answer ||
            "Кадр " + (b.frame + 1) + " / 4 · Ответили " + b.ready.length}
        </h2>
      </div>
    );
  return (
    <>
      <h2>{v.confirmed ? "Ответ принят" : "Что на фото?"}</h2>
      <div className="grid">
        {(v.confirmed ? ["Уверен", "Сомневаюсь"] : v.options).map(
          (value: string) => (
            <button
              className={
                (v.confirmed ? v.confidence : v.selected) === value
                  ? "selected"
                  : ""
              }
              key={value}
              onClick={() =>
                send(v.confirmed ? "photo_confidence" : "photo_choose", {
                  value,
                })
              }
            >
              {value}
            </button>
          ),
        )}
      </div>
      {!v.confirmed && (
        <button
          className="primary"
          disabled={!v.selected}
          onClick={() => send("photo_lock")}
        >
          Фиксировать · {4 - b.frame} б.
        </button>
      )}
    </>
  );
}
