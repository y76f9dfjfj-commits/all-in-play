import { test, expect, type Page } from "@playwright/test";
import type { Snapshot, View } from "../src/network";

declare global {
  interface Window {
    cipherSounds: number;
    cipherAudioState: string;
  }
}
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
function solve(puzzle: View): string {
  const d = puzzle.data;
  let expected: unknown;
  if (puzzle.type === "sequence") {
    expected = [
      d.row[d.row.length - (d.row[0][0] === d.row[2][0] ? 2 : 3)][0],
      d.row[d.row.length - 2][1],
      0,
    ];
  } else if (puzzle.type === "pattern")
    expected = [(d.grid[7][0] + 1) % 4, d.grid[7][1], d.grid[5][2]];
  else if (puzzle.type === "maze") {
    const reached = new Set([0]);
    let changed = true;
    while (changed) {
      const size = reached.size;
      for (const [a, b] of d.edges) {
        if (reached.has(a)) reached.add(b);
        if (reached.has(b)) reached.add(a);
      }
      changed = size !== reached.size;
    }
    expected = d.exits.findIndex((n: number) => reached.has(n));
  } else {
    let points: number[][] = d.shape;
    const rotations: string[] = [];
    for (let i = 0; i < 4; i++) {
      points = points.map(([x, y]) => [-y, x]);
      const left = Math.min(...points.map((p) => p[0])),
        top = Math.min(...points.map((p) => p[1]));
      points = points
        .map(([x, y]) => [x - left, y - top])
        .sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      rotations.push(JSON.stringify(points));
    }
    return puzzle.options.find((o: View) =>
      rotations.includes(JSON.stringify(o.drawing)),
    ).id;
  }
  return puzzle.options.find(
    (o: View) => JSON.stringify(o.drawing) === JSON.stringify(expected),
  ).id;
}

test.beforeEach(async ({ request }) => {
  expect((await request.post("/test/reset")).ok()).toBeTruthy();
});

test("Шифр: 2/3/4 игрока, помощь, reconnect, меню и повтор", async ({
  browser,
  request,
}, info) => {
  test.setTimeout(180000);
  const snapshots = new Map<Page, Snapshot>(),
    errors: string[] = [];
  async function open(path: string, width: number, height: number) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.addInitScript(() => {
      window.cipherSounds = 0;
      const resume = AudioContext.prototype.resume;
      AudioContext.prototype.resume = function () {
        window.cipherAudioState = this.state;
        this.addEventListener("statechange", () => {
          window.cipherAudioState = this.state;
        });
        return resume.call(this);
      };
      const start = OscillatorNode.prototype.start;
      OscillatorNode.prototype.start = function (when?: number) {
        window.cipherSounds++;
        start.call(this, when);
      };
    });
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("websocket", (ws) =>
      ws.on("framereceived", (event) => {
        const value = JSON.parse(String(event.payload));
        if (value.type === "snapshot") snapshots.set(page, value);
      }),
    );
    await page.goto(path);
    return page;
  }
  const tv = await open("/tv", 1280, 720);
  const { code } = await (await request.get("/api/bootstrap")).json();
  const phones: Page[] = [];
  for (let i = 0; i < 4; i++) {
    const p = await open(
      "/play?room=" + code,
      [320, 375, 390, 430][i],
      [568, 667, 844, 932][i],
    );
    await p
      .locator("input")
      .last()
      .fill("Друг " + i);
    await click(p, "Аватар " + (i + 1));
    await click(p, "Войти в игру");
    await expect(p.locator(".games .tile")).toHaveCount(10);
    phones.push(p);
  }
  const host = phones[0];
  await expect(tv.locator(".games .tile")).toHaveCount(10);
  for (const viewport of [
    { width: 1280, height: 720 },
    { width: 1920, height: 1080 },
  ]) {
    await tv.setViewportSize(viewport);
    const box = await tv.locator(".games").boundingBox();
    expect(box!.y + box!.height).toBeLessThan(viewport.height);
    await tv.screenshot({
      path: info.outputPath(`menu-${viewport.width}.png`),
    });
  }
  await tv.setViewportSize({ width: 1280, height: 720 });
  async function jump(seconds: number) {
    expect((await request.post("/test/advance/" + seconds)).ok()).toBeTruthy();
  }
  async function answer(p: Page) {
    const v = snapshots.get(p)!.private;
    await p.locator(`[data-option="${solve(v.puzzle)}"]`).click();
    await expect
      .poll(() => snapshots.get(p)!.private.cellsLeft)
      .toBe(v.cellsLeft - 1);
  }
  for (const n of [2, 3, 4]) {
    await host.locator("[data-game=cipher]").click();
    await click(host, "Выбрать по голосам");
    await host.locator("summary").click();
    await host
      .locator("select")
      .first()
      .selectOption(String(n - 2));
    await expect
      .poll(() => snapshots.get(host)!.public.settings.level)
      .toBe(n - 2);
    await Promise.all(
      phones.map((p, i) => click(p, i < n ? "Играю" : "Пропускаю")),
    );
    await expect(
      host.getByRole("button", { name: "Начать раунд", exact: true }),
    ).toBeEnabled();
    await click(host, "Начать раунд");
    await expect(tv.locator(".count")).toBeVisible();
    await jump(3);
    for (let lock = 1; lock <= 3; lock++) {
      await expect(tv.locator(".play")).toHaveAttribute(
        "data-step",
        String(lock),
      );
      await expect(tv.locator(".play")).toHaveAttribute("data-stage", "active");
      for (const p of phones.slice(0, n)) {
        await expect(p.locator(".cipher-options button")).toHaveCount(4);
        const box = await p
          .locator(".cipher-options button")
          .first()
          .boundingBox();
        expect(box!.height).toBeGreaterThanOrEqual(64);
        expect(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBe(true);
      }
      if (n === 4 && lock === 1) {
        for (const [i, p] of phones.entries())
          await p.screenshot({
            path: info.outputPath(`hard-${i}.png`),
            fullPage: true,
          });
      }
      if (n === 2 && lock === 1) {
        const other = phones[1],
          original = snapshots.get(other)!.private.puzzle.id;
        await other.reload();
        await expect(other.locator(".cipher-task")).toHaveAttribute(
          "data-puzzle",
          original,
        );
        await click(host, "Пауза");
        await expect(tv.getByText(/Время остановлено/)).toBeVisible();
        await jump(100);
        await click(host, "Продолжить");
        await expect(tv.locator(".count")).toBeVisible();
        await jump(3);
        await expect(host.locator(".cipher-options")).toBeVisible();
        const puzzle = snapshots.get(host)!.private.puzzle;
        const wrong = puzzle.options.find(
          (o: View) => o.id !== solve(puzzle),
        ).id;
        await host.locator(`[data-option="${wrong}"]`).click();
        await expect(host.getByRole("status")).toContainText("через 3 секунды");
        await expect(
          host.locator(".cipher-options button:enabled"),
        ).toHaveCount(0);
        await jump(3);
        await expect(host.locator(".cipher-task")).not.toHaveAttribute(
          "data-puzzle",
          puzzle.id,
        );
        const silent = await tv.evaluate(() => window.cipherSounds);
        await answer(host);
        expect(await tv.evaluate(() => window.cipherSounds)).toBe(silent);
        await click(tv, "Звук");
        await expect(tv.getByRole("button", { name: "Звук" })).toContainText(
          "Без звука",
        );
        await answer(host);
        await expect
          .poll(() =>
            tv.evaluate(() => [window.cipherSounds, window.cipherAudioState]),
          )
          .toEqual([silent + 1, "running"]);
        await click(host, "Помочь");
        await expect(
          other.locator(".cipher-options button:disabled"),
        ).toHaveCount(1);
        await click(host, "Помочь");
        await expect(
          other.locator(".cipher-options button:disabled"),
        ).toHaveCount(2);
        await expect(
          host.getByRole("button", { name: "Помочь", exact: true }),
        ).toBeDisabled();
        await other.screenshot({
          path: info.outputPath("maze-phone.png"),
          fullPage: true,
        });
        await tv.screenshot({ path: info.outputPath("safe-tv.png") });
      }
      for (const p of phones.slice(0, n)) {
        while (snapshots.get(p)!.private.cellsLeft) await answer(p);
      }
      await expect(
        tv.getByText("Замок открыт!", { exact: true }),
      ).toBeVisible();
      await expect(
        tv.locator('.cipher-symbols [data-open="true"]'),
      ).toHaveCount(4);
      await jump(3);
    }
    await expect(tv.getByText("Идеально!", { exact: true })).toBeVisible();
    await expect(tv.getByText(/Открыто 3 из 3 замков/)).toBeVisible();
    if (n === 2)
      await expect.poll(() => tv.evaluate(() => window.cipherSounds)).toBe(12);
    for (const p of phones)
      expect(await p.evaluate(() => window.cipherSounds)).toBe(0);
    await click(host, "Выбрать игру");
    await expect(tv.locator(".games .tile")).toHaveCount(10);
  }
  // Повтор после меню, затем все три замка истекают без ответа.
  await host.locator("[data-game=cipher]").click();
  await click(host, "Выбрать по голосам");
  await Promise.all(
    phones.map((p, i) => click(p, i < 2 ? "Играю" : "Пропускаю")),
  );
  await click(host, "Начать раунд");
  await expect(tv.locator(".count")).toBeVisible();
  await jump(3);
  await expect(tv.locator(".cipher-safe")).toBeVisible();
  await jump(90);
  await expect(tv.getByText("Замок остался закрыт")).toBeVisible();
  await jump(189);
  await expect(tv.getByText(/Открыто 0 из 3 замков/)).toBeVisible();
  await click(host, "Выбрать игру");
  for (const p of phones.reverse()) {
    p.once("dialog", (d) => d.accept());
    await click(p, "Выйти");
    await expect(p.getByText("Войти в игру")).toBeVisible();
    await p.close();
  }
  expect(errors).toEqual([]);
  await tv.close();
});
