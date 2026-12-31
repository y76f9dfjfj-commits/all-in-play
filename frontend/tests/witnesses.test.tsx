// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render } from "@testing-library/react";
import { Witnesses } from "../src/witnesses";
import type { Snapshot } from "../src/network";

vi.mock("../src/network", () => ({ tv: true }));

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

function snapshot(level = 0, selected = "unknown"): Snapshot {
  return {
    phase: "PLAYING",
    roomId: "room",
    phaseId: "reveal",
    roundId: "round",
    revision: 1,
    lobbyRevision: 1,
    serverTimeMs: 0,
    deadlineMs: 8000,
    me: "",
    control: false,
    public: {
      players: [],
      host: "",
      gameId: "witnesses",
      reason: "",
      requested: false,
      rounds: 0,
      achievements: 0,
      aborted: false,
      settings: {
        level,
        pace: 0,
        competitive: false,
        winter: false,
        reduced: false,
        duration: 180,
        fields: 5,
      },
      board: {
        stage: "reveal",
        scene: {
          background: 0,
          gifts: 2,
          candles: 3,
          scarves: ["красный", "синий", "зелёный"],
          place: "справа",
          items: ["книга", "чашка", "ключ"],
          decorations: [],
        },
        details: [
          { id: "gifts", text: "Подарки", correct: "2" },
          { id: "candles", text: "Свечи", correct: "3" },
          { id: "scarf", text: "Левый шарф", correct: "красный" },
          {
            id: "detail",
            text: "Деталь",
            correct: ["зелёный", "справа", "чашка"][level],
          },
        ].map((d) => ({ ...d, selected, match: false })),
      },
    },
    private: {},
  };
}

describe("Свидетели: сравнение сцен", () => {
  it.each([0, 1, 2])(
    "показывает неизвестные детали без оценки, уровень %i",
    (level) => {
      vi.useFakeTimers();
      const s = snapshot(level);
      const original = JSON.stringify(s.public.board.scene);
      const { container } = render(<Witnesses s={s} send={vi.fn()} />);
      const pictures = container.querySelectorAll("svg");
      expect(
        pictures[0].querySelectorAll('[aria-label="Не помню"]'),
      ).toHaveLength(4);
      expect(
        pictures[1].querySelectorAll('[aria-label="Не помню"]'),
      ).toHaveLength(0);
      for (let i = 0; i < 4; i++) {
        expect(container.textContent).not.toContain("Верный ответ");
        expect(container.textContent).not.toContain("Совпало!");
        expect(
          container.querySelectorAll('[aria-label^="Расхождение"]'),
        ).toHaveLength(0);
        act(() => vi.advanceTimersByTime(1800));
      }
      expect(JSON.stringify(s.public.board.scene)).toBe(original);
    },
  );

  it.each([0, 1, 2])(
    "выделяет соответствующие объекты обеих сцен, уровень %i",
    (level) => {
      vi.useFakeTimers();
      const s = snapshot(level, "1");
      s.public.board.details[2].selected = "жёлтый";
      s.public.board.details[3].selected = ["жёлтый", "слева", "книга"][level];
      const { container } = render(<Witnesses s={s} send={vi.fn()} />);
      for (const label of [
        "подарки",
        "свечи",
        "левый шарф",
        ["правый шарф", "ёлка", "предмет среднего персонажа"][level],
      ]) {
        const highlights = container.querySelectorAll(
          `[aria-label="Расхождение: ${label}"]`,
        );
        expect(highlights).toHaveLength(2);
        for (const mark of highlights) {
          expect(Number(mark.getAttribute("width"))).toBeLessThan(400);
          expect(Number(mark.getAttribute("height"))).toBeLessThan(300);
        }
        act(() => vi.advanceTimersByTime(1800));
      }
    },
  );

  it("подписывает цвета при наблюдении", () => {
    const s = snapshot();
    s.public.board.stage = "observe";
    const { container } = render(<Witnesses s={s} send={vi.fn()} />);
    for (const color of s.public.board.scene.scarves) {
      expect(container.querySelector("svg")?.textContent).toContain(color);
    }
  });

  it("не выделяет правильные ответы как расхождения", () => {
    const s = snapshot();
    s.public.board.details = s.public.board.details.map(
      (d: { correct: string }) => ({
        ...d,
        selected: d.correct,
        match: true,
      }),
    );
    const { container } = render(<Witnesses s={s} send={vi.fn()} />);
    expect(container.textContent).toContain("Совпало!");
    expect(container.textContent).toContain("Совпадений: 4 / 4");
    expect(
      container.querySelectorAll('[aria-label^="Расхождение"]'),
    ).toHaveLength(0);
    expect(container.querySelectorAll('[aria-label="Не помню"]')).toHaveLength(
      0,
    );
  });
});
