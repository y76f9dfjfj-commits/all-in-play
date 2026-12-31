import { tv, type Snapshot, type Send } from "./network";
import "./clues.css";

type Option = { id: string; name: string; image: string };
export function Clues({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private;
  const reveal = b.stage === "reveal";
  return (
    <div className="clues-game">
      <h2>
        {b.category} · Предмет {b.itemIndex} / {b.itemTotal}
      </h2>
      {reveal ? (
        <div className="clues-reveal">
          <img src={b.answer.image} alt={b.answer.name} />
          <div>
            <h2>{b.answer.name}</h2>
            <p>{b.success ? "Угадали!" : "Вот что было загадано"}</p>
            <ul>
              {b.clues.map((clue: string) => (
                <li key={clue}>{clue}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : (
        <>
          {tv ? (
            <div className="clues-hidden" aria-label="Закрытая карточка">
              ?
            </div>
          ) : (
            <ul className="clues-personal">
              {(v.myClues ?? []).map((clue: string) => (
                <li key={clue}>{clue}</li>
              ))}
            </ul>
          )}
          <p role="status">
            {b.disagree
              ? "Договоритесь"
              : b.attemptsLeft === 1
                ? "Попробуйте ещё: неверный вариант убран"
                : "Обсудите подсказки вслух"}{" "}
            · Попыток: {b.attemptsLeft}
          </p>
          <div className="clues-options">
            {b.options.map((o: Option) =>
              tv ? (
                <div className="clues-option" key={o.id}>
                  <img src={o.image} alt="" />
                  <span>{o.name}</span>
                </div>
              ) : (
                <button
                  key={o.id}
                  data-option={o.id}
                  className={
                    "clues-option " + (v.selectedId === o.id ? "selected" : "")
                  }
                  disabled={!v.allowedActions?.includes("select_option")}
                  onClick={() => send("select_option", { optionId: o.id })}
                >
                  <img src={o.image} alt="" />
                  <span>{o.name}</span>
                </button>
              ),
            )}
          </div>
          {tv ? (
            <div className="row">
              {s.public.players
                .filter((p) => p.status === "active")
                .map((p) => (
                  <span
                    className={
                      b.readyPlayerIds.includes(p.id) ? "pill lit" : "pill"
                    }
                    key={p.id}
                  >
                    {b.readyPlayerIds.includes(p.id) ? "✓" : "○"} {p.name}
                    {!p.online && " · нет связи"}
                  </span>
                ))}
            </div>
          ) : (
            <button
              className="primary"
              disabled={
                !v.allowedActions?.length || (!v.confirmed && !v.selectedId)
              }
              onClick={() => send(v.confirmed ? "reopen" : "confirm")}
            >
              {v.confirmed ? "Изменить" : "Подтвердить"}
            </button>
          )}
        </>
      )}
    </div>
  );
}
