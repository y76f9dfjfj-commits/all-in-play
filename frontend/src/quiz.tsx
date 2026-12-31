import { tv, type Snapshot, type Send } from "./network";
import "./quiz.css";

export const quizTeams: Record<string, string> = {
  owls: "🦉 Совы",
  snowmen: "☃ Снеговики",
};

export function QuizTeams({ s, send }: { s: Snapshot; send: Send }) {
  const ready = s.public.players.filter(
    (p) => p.status === "ready" && p.online,
  );
  if (ready.length < 4)
    return (
      <p>Одна команда — 🦉 Совы. Все советуются и выбирают одинаковый ответ.</p>
    );
  return (
    <div className="quiz-teams">
      <p>Выберите две команды по два человека.</p>
      {Object.entries(quizTeams).map(([id, name]) => (
        <div key={id}>
          <strong>{name}</strong>
          <p>
            {ready
              .filter((p) => s.public.board.teams[p.id] === id)
              .map((p) => p.name)
              .join(", ") || "Пока никого"}
          </p>
          {!tv && ready.some((p) => p.id === s.me) && (
            <button
              className={s.public.board.teams[s.me] === id ? "selected" : ""}
              onClick={() => send("join_team", { value: id })}
            >
              В команду «{name.slice(2).trim()}»
            </button>
          )}
        </div>
      ))}
      {s.public.host === s.me && (
        <button onClick={() => send("shuffle_teams")}>Перемешать</button>
      )}
    </div>
  );
}

export function Quiz({ s, send }: { s: Snapshot; send: Send }) {
  const b = s.public.board,
    v = s.private,
    reveal = b.stage === "reveal";
  const partners = Object.entries(v.partnerSelections || {}) as [
    string,
    string | null,
  ][];
  return (
    <div className="quiz" data-question={b.questionId}>
      <p>
        Раунд {b.round} ·{" "}
        {
          ["Поттериана", "Новогодние фильмы", "Финал: вперемешку · очки ×2"][
            b.round - 1
          ]
        }{" "}
        · Вопрос {b.questionIndex}/5
      </p>
      <div className="quiz-scores">
        {Object.entries(b.scores).map(([team, score]) => (
          <span className="pill" key={team}>
            {quizTeams[team]} · {String(score)}{" "}
            {b.teamReady[team] ? "✓ Ответ принят" : "○ Обсуждают"}
          </span>
        ))}
      </div>
      {!tv && v.team && <h2>{quizTeams[v.team]}</h2>}
      <h2 className="quiz-question">{b.question}</h2>
      <div className="quiz-options">
        {b.options.map((option: string, index: number) => (
          <button
            key={index}
            data-option={index}
            className={
              (reveal && b.correct === index ? "correct " : "") +
              (v.selectedId === String(index) ? "selected" : "")
            }
            disabled={tv || !v.allowedActions?.includes("select_answer")}
            onClick={() =>
              send("select_answer", {
                questionId: b.questionId,
                optionId: String(index),
              })
            }
          >
            <span>{"АБВГ"[index]}.</span> {option}
            {reveal && b.correct === index ? " ✓" : ""}
          </button>
        ))}
      </div>
      {!reveal &&
        partners.map(([id, choice]) => (
          <p key={id}>
            {s.public.players.find((p) => p.id === id)?.name}:{" "}
            {choice === null ? "ещё выбирает" : b.options[Number(choice)]}
          </p>
        ))}
      {!reveal && v.team && (
        <p role="status">
          {b.teamReady[v.team]
            ? "Ответ команды принят"
            : "Советуйтесь: ответ будет принят, когда выбор совпадёт."}
        </p>
      )}
      {reveal && (
        <div className="quiz-reveal">
          <h3>Верный ответ: {b.options[b.correct]}</h3>
          <p>{b.explanation}</p>
          {Object.keys(b.scores).map((team) => (
            <p key={team}>
              {quizTeams[team]}:{" "}
              {b.teamAnswers[team] === undefined
                ? "Нет общего ответа"
                : b.options[Number(b.teamAnswers[team])]}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
