import { Quiz } from "./quiz";
import { Clues } from "./clues";
import { Witnesses } from "./witnesses";
import { Cipher } from "./cipher";
import { Potion } from "./potion";
import { Treasure } from "./treasure";
import { Factory } from "./factory";
import { Creative, Memory, Photo } from "./creative";
import { LockKeyhole, LockKeyholeOpen } from "lucide-react";
import { SymbolCard } from "./art";
import { tv, type Send, type Snapshot } from "./network";

export function Game({ s, send }: { s: Snapshot; send: Send }) {
  const { board: b, players, gameId: id } = s.public,
    v = s.private;
  const reveal = b.stage === "reveal";
  if (id === "quiz") return <Quiz s={s} send={send} />;
  if (id === "clues") return <Clues s={s} send={send} />;
  if (id === "witnesses") return <Witnesses key={`${s.roundId}-${b.number}`} s={s} send={send} />;
  if (id === "cipher") return <Cipher s={s} send={send} />;
  if (id === "sync") {
    const Lock = b.success ? LockKeyholeOpen : LockKeyhole;
    return tv || reveal ? (
      <div className="center scene">
        <div className={"vault " + (b.success ? "won" : "")}>
          <Lock size="55%" />
        </div>
        {reveal ? (
          <>
            <h2>
              <SymbolCard name={b.answer} />
            </h2>
            <p>{b.success ? "Замок открыт!" : "Попробуем ещё!"}</p>
          </>
        ) : (
          <>
            <h2>Что есть у всех?</h2>
            <div className="row">
              {players
                .filter((p) => p.status === "active")
                .map((p) => (
                  <span
                    className={b.ready.includes(p.id) ? "pill lit" : "pill"}
                    key={p.id}
                  >
                    {b.ready.includes(p.id) ? "✓" : "○"} {p.name}
                  </span>
                ))}
            </div>
          </>
        )}
      </div>
    ) : (
      <>
        <h2>Найди общий символ</h2>
        <div className="grid">
          {v.options.map((x: string) => (
            <button
              key={x}
              className={v.selected === x ? "selected" : ""}
              disabled={v.confirmed}
              onClick={() => send("select_option", { value: x })}
            >
              <SymbolCard name={x} />
            </button>
          ))}
        </div>
        <button
          className="primary"
          disabled={!v.selected}
          onClick={() => send(v.confirmed ? "reopen" : "confirm")}
        >
          {v.confirmed ? "Изменить" : "Подтвердить выбор"}
        </button>
      </>
    );
  }
  if (id === "news" || id === "creature") return <Creative s={s} send={send} />;
  if (id === "memory") return <Memory key={s.phaseId} s={s} send={send} />;
  if (id === "photo") return <Photo s={s} send={send} />;
  if (id === "factory") return <Factory s={s} send={send} />;
  if (id === "treasure") return <Treasure s={s} send={send} />;
  if (id === "potion") return <Potion s={s} send={send} />;
  throw Error("Нет экрана игры " + id);
}
