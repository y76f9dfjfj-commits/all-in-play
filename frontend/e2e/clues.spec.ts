import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { Snapshot } from "../src/network";

declare global {
  interface Window {
    cluesSounds: number;
    cluesAudio: string;
  }
}
const content = JSON.parse(
  readFileSync("../backend/content/clues.json", "utf8"),
) as { id: string; clues: string[] }[];
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
test.beforeEach(async ({ request }) => {
  await request.post("/test/reset");
});
test("Подсказки: полный раунд 2/3/4, ошибки, звук, reconnect и повтор", async ({
  browser,
  request,
}, info) => {
  test.setTimeout(180000);
  const snapshots = new Map<Page, Snapshot>(),
    errors: string[] = [];
  async function open(path: string, width: number, height: number) {
    const p = await browser.newPage({ viewport: { width, height } });
    p.on("pageerror", (e) => errors.push(e.message));
    await p.addInitScript(() => {
      window.cluesSounds = 0;
      const start = OscillatorNode.prototype.start;
      OscillatorNode.prototype.start = function (when?: number) {
        window.cluesSounds++;
        start.call(this, when);
      };
      const resume = AudioContext.prototype.resume;
      AudioContext.prototype.resume = function () {
        this.addEventListener("statechange", () => {
          window.cluesAudio = this.state;
        });
        window.cluesAudio = this.state;
        return resume.call(this);
      };
    });
    await p.route("**/*", (r) =>
      new URL(r.request().url()).hostname === "127.0.0.1"
        ? r.continue()
        : r.abort(),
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
    await expect(p.locator("[data-game=clues]")).toBeVisible();
    phones.push(p);
  }
  const host = phones[0];
  const jump = async (seconds: number) => {
    expect((await request.post("/test/advance/" + seconds)).ok()).toBeTruthy();
  };
  for (const n of [2, 3, 4]) {
    await host.locator("[data-game=clues]").click();
    await click(host, "Выбрать по голосам");
    await host.locator("summary").click();
    await host
      .locator("select")
      .first()
      .selectOption(String(n - 2));
    await expect
      .poll(() => snapshots.get(host)?.public.settings.level)
      .toBe(n - 2);
    await Promise.all(
      phones.map((p, i) => click(p, i < n ? "Играю" : "Пропускаю")),
    );
    await click(host, "Начать раунд");
    await expect(tv.locator(".count")).toBeVisible();
    await jump(3);
    const active = phones.slice(0, n);
    for (let i = 1; i <= 5; i++) {
      await expect
        .poll(() => snapshots.get(tv)?.public.board.itemIndex)
        .toBe(i);
      await expect(tv.locator(".play")).toHaveAttribute("data-stage", "active");
      await Promise.all(
        active.map((p) =>
          expect(p.locator(".clues-options button")).toHaveCount(
            n === 2 ? 4 : 6,
          ),
        ),
      );
      await Promise.all(
        active.map((p) =>
          expect.poll(() => snapshots.get(p)?.public.board.itemIndex).toBe(i),
        ),
      );
      const board = snapshots.get(tv)!.public.board;
      expect(board.answer).toBeUndefined();
      expect(board.clues).toBeUndefined();
      const clues = active.flatMap((p) => snapshots.get(p)!.private.myClues);
      const answer = content.find((c) =>
        c.clues.every((x) => clues.includes(x)),
      )!.id;
      if (i === 1) {
        await expect(tv.locator(".clues-option img").first()).toBeVisible();
        const images = tv.locator(".clues-option img");
        await expect(images).toHaveCount(n === 2 ? 4 : 6);
        await expect
          .poll(() =>
            images.evaluateAll((elements) =>
              elements.every(
                (img) =>
                  (img as HTMLImageElement).complete &&
                  (img as HTMLImageElement).naturalWidth > 0,
              ),
            ),
          )
          .toBeTruthy();
        const box = await tv.locator(".clues-game").boundingBox();
        expect(box!.y + box!.height).toBeLessThan(720);
        expect(
          await host.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBeTruthy();
        expect(
          (await host.locator(".clues-option").first().boundingBox())!.height,
        ).toBeGreaterThanOrEqual(64);
        await tv.screenshot({ path: info.outputPath(`clues-${n}-tv.png`) });
        await host.screenshot({
          path: info.outputPath(`clues-${n}-phone.png`),
          fullPage: true,
        });
      }
      if (n === 2 && i === 1) {
        const wrong = board.options.find(
          (o: { id: string }) => o.id !== answer,
        ).id;
        await active[0].locator(`[data-option="${answer}"]`).click();
        await active[1].locator(`[data-option="${wrong}"]`).click();
        await Promise.all(active.map((p) => click(p, "Подтвердить")));
        await expect(tv.getByRole("status")).toContainText("Договоритесь");
        expect(snapshots.get(tv)!.public.board.attemptsLeft).toBe(2);
        await Promise.all(active.map((p) => click(p, "Изменить")));
        await Promise.all(
          active.map((p) => p.locator(`[data-option="${wrong}"]`).click()),
        );
        await Promise.all(active.map((p) => click(p, "Подтвердить")));
        await expect
          .poll(() => snapshots.get(tv)!.public.board.attemptsLeft)
          .toBe(1);
        await expect(host.locator(`[data-option="${wrong}"]`)).toHaveCount(0);
        await active[1].locator(`[data-option="${answer}"]`).click();
        await click(host, "Пауза");
        await active[1].reload();
        await jump(100);
        await expect(active[1].getByText(/Время остановлено/)).toBeVisible();
        await click(host, "Продолжить");
        await expect(tv.locator(".count")).toBeVisible();
        await jump(3);
        await expect(active[1].locator(".selected")).toHaveAttribute(
          "data-option",
          answer,
        );
      }
      if (n === 2 && i === 2) {
        await click(tv, "Звук");
        await expect
          .poll(() => tv.evaluate(() => window.cluesAudio))
          .toBe("running");
      }
      const sounds = await tv.evaluate(() => window.cluesSounds);
      if (n === 3 && i === 5) await jump(90);
      else {
        await Promise.all(
          active.map((p) => p.locator(`[data-option="${answer}"]`).click()),
        );
        await Promise.all(active.map((p) => click(p, "Подтвердить")));
      }
      await expect(tv.locator(".play")).toHaveAttribute("data-stage", "reveal");
      if (n === 2 && i === 1)
        expect(await tv.evaluate(() => window.cluesSounds)).toBe(0);
      else
        await expect
          .poll(() => tv.evaluate(() => window.cluesSounds))
          .toBeGreaterThan(sounds);
      for (const p of active)
        expect(await p.evaluate(() => window.cluesSounds)).toBe(0);
      await expect
        .poll(() => snapshots.get(tv)!.public.board.answer?.id)
        .toBe(answer);
      if (i === 1)
        await tv.screenshot({ path: info.outputPath(`clues-${n}-reveal.png`) });
      await Promise.all(
        active.map((p) =>
          expect(p.locator(".play")).toHaveAttribute("data-stage", "reveal"),
        ),
      );
      await jump(7);
    }
    await expect(tv.locator(".results")).toBeVisible();
    expect(snapshots.get(tv)!.public.board.score).toBe(n === 3 ? 4 : 5);
    await click(host, "Ещё раз");
    await expect(host.locator(".rules")).toBeVisible();
    await click(host, "Выбрать игру");
    await expect(host.locator(".games")).toBeVisible();
  }
  expect(errors).toEqual([]);
  await Promise.all([tv, ...phones].map((p) => p.context().close()));
});
