import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { Snapshot } from "../src/network";

const content = JSON.parse(
  readFileSync("../backend/games/quiz.json", "utf8"),
) as { id: string; correct: number }[];
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
declare global {
  interface Window {
    quizSounds: number;
  }
}

test.beforeEach(async ({ request }) => {
  await request.post("/test/reset");
});
for (const n of [2, 3, 4])
  test(`Квиз: ${n} игрока, вся партия и повтор`, async ({
    browser,
    request,
  }, info) => {
    const snapshots = new Map<Page, Snapshot>(),
      errors: string[] = [];
    async function open(path: string, width: number, height: number) {
      const p = await browser.newPage({ viewport: { width, height } });
      p.on("pageerror", (e) => errors.push(e.message));
      await p.addInitScript(() => {
        window.quizSounds = 0;
        const start = OscillatorNode.prototype.start;
        OscillatorNode.prototype.start = function (when?: number) {
          window.quizSounds++;
          start.call(this, when);
        };
      });
      await p.route("**/*", (route) =>
        new URL(route.request().url()).hostname === "127.0.0.1"
          ? route.continue()
          : route.abort(),
      );
      p.on("websocket", (ws) =>
        ws.on("framereceived", (event) => {
          const value = JSON.parse(String(event.payload));
          if (value.type === "snapshot") snapshots.set(p, value);
        }),
      );
      await p.goto(path);
      return p;
    }
    const tv = await open("/tv", 1280, 720);
    const { code } = await (await request.get("/api/bootstrap")).json();
    const phones: Page[] = [];
    for (let i = 0; i < 4; i++) {
      const p = await open("/play?room=" + code, [320, 375, 390, 430][i], 844);
      await p
        .locator("input")
        .last()
        .fill("Друг " + i);
      await click(p, "Аватар " + (i + 1));
      await click(p, "Войти в игру");
      await expect(p.locator("[data-game=quiz]")).toBeVisible();
      phones.push(p);
    }
    const host = phones[0],
      active = phones.slice(0, n);
    const jump = async (seconds: number) => {
      expect(
        (await request.post("/test/advance/" + seconds)).ok(),
      ).toBeTruthy();
    };
    async function prepare() {
      for (const [i, p] of phones.entries())
        await click(p, i < n ? "Играю" : "Пропускаю");
      if (n === 4) {
        await expect(
          host.getByRole("button", { name: "Начать раунд", exact: true }),
        ).toBeDisabled();
        for (const [i, p] of phones.entries())
          await p
            .getByRole("button", {
              name: i < 2 ? /В команду.*Совы/ : /В команду.*Снеговики/,
            })
            .click();
        await expect(
          host.getByRole("button", { name: "Начать раунд", exact: true }),
        ).toBeEnabled();
        await click(host, "Перемешать");
      }
      await click(host, "Начать раунд");
      await expect(tv.locator(".count")).toBeVisible();
      await jump(3);
      await expect(tv.locator(".quiz")).toBeVisible();
    }
    await host.locator("[data-game=quiz]").click();
    await click(host, "Выбрать по голосам");
    await prepare();
    const first = snapshots.get(tv)!.public.board.questionId;
    for (let number = 1; number <= 15; number++) {
      await expect(tv.locator(".play")).toHaveAttribute(
        "data-step",
        String(number),
      );
      await expect(tv.locator(".play")).toHaveAttribute("data-stage", "active");
      const board = snapshots.get(tv)!.public.board;
      expect(board.correct).toBeUndefined();
      expect(board.explanation).toBeUndefined();
      expect(board.teamAnswers).toBeUndefined();
      expect(snapshots.get(tv)!.private).toEqual({});
      if (n < 4) expect(snapshots.get(phones[3])!.private).toEqual({});
      const correct = content.find((c) => c.id === board.questionId)!.correct;
      for (const p of active) {
        await expect(p.locator(".quiz-options button")).toHaveCount(4);
        expect(
          (await p.locator(".quiz-options button").first().boundingBox())!
            .height,
        ).toBeGreaterThanOrEqual(64);
        expect(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
      }
      if (number === 1) {
        await active[0].locator(`[data-option="${correct}"]`).click();
        await expect
          .poll(() => snapshots.get(active[0])?.private.selectedId)
          .toBe(String(correct));
        await active[0].reload();
        await expect(
          active[0].locator(`[data-option="${correct}"]`),
        ).toHaveClass(/selected/);
        await click(host, "Пауза");
        await expect(tv.getByText(/Время остановлено/)).toBeVisible();
        await jump(100);
        await click(host, "Продолжить");
        await expect(tv.locator(".count")).toBeVisible();
        await jump(3);
        await expect(tv.locator(".quiz")).toHaveAttribute(
          "data-question",
          board.questionId,
        );
        expect(await tv.evaluate(() => window.quizSounds)).toBe(0);
        await click(tv, "Звук");
        await expect(tv.getByRole("button", { name: "Звук" })).toContainText(
          "Без звука",
        );
        await active[1].locator(`[data-option="${(correct + 1) % 4}"]`).click();
        await expect
          .poll(() => snapshots.get(active[1])?.private.selectedId)
          .toBe(String((correct + 1) % 4));
        await expect(tv.locator(".play")).toHaveAttribute(
          "data-stage",
          "active",
        );
        await tv.screenshot({
          path: info.outputPath("quiz-tv.png"),
          fullPage: true,
        });
        await active[0].screenshot({
          path: info.outputPath("quiz-phone.png"),
          fullPage: true,
        });
      }
      if (number === 2) {
        // Несогласие/отсутствие ответов до таймаута не приносит очков.
        await jump(45);
      } else {
        for (const p of active) {
          if (
            snapshots.get(p)!.private.allowedActions.includes("select_answer")
          ) {
            await p.locator(`[data-option="${correct}"]`).click();
            await expect
              .poll(() => snapshots.get(p)?.private.selectedId)
              .toBe(String(correct));
          }
        }
      }
      await expect(tv.locator(".play")).toHaveAttribute("data-stage", "reveal");
      await expect(tv.locator(".quiz-reveal")).toContainText("Верный ответ");
      expect(snapshots.get(tv)!.public.board.correct).toBe(correct);
      await jump(7);
    }
    await expect(tv.locator(".results")).toBeVisible();
    expect(Object.values(snapshots.get(tv)!.public.board.scores)).toEqual(
      n === 4 ? [19, 19] : [19],
    );
    if (n === 4)
      await expect(
        tv.getByText("Победила дружба", { exact: true }),
      ).toBeVisible();
    expect(await tv.evaluate(() => window.quizSounds)).toBe(29);
    for (const p of phones)
      expect(await p.evaluate(() => window.quizSounds)).toBe(0);
    await click(host, "Ещё раз");
    await prepare();
    expect(snapshots.get(tv)!.public.board.questionId).not.toBe(first);
    await click(host, "Пауза");
    await expect(tv.getByText(/Время остановлено/)).toBeVisible();
    host.once("dialog", (dialog) => dialog.accept());
    await click(host, "Завершить раунд");
    // Подтверждение завершения встроено в обработчик кнопки.
    await expect(tv.locator(".results")).toBeVisible();
    await click(host, "Выбрать игру");
    await expect(tv.locator(".games .tile")).toHaveCount(12);
    expect(errors).toEqual([]);
    for (const p of [...phones, tv]) await p.close();
  });
