import { test, expect, type Page } from "@playwright/test";
const click = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true }).click();
test.setTimeout(360000);
test.beforeEach(async ({ request }) => {
  expect((await request.post("/test/reset")).ok()).toBeTruthy();
});
test("Вечер", async ({ browser, request }, testInfo) => {
  const errors: string[] = [];
  async function open(path: string, width: number, height: number) {
    const p = await browser.newPage({ viewport: { width, height } });
    p.on("pageerror", (err) => {
      errors.push(err.message);
      console.error(err.message);
    });
    await p.route("**/*", (r) =>
      new URL(r.request().url()).hostname === "127.0.0.1"
        ? r.continue()
        : r.abort(),
    );
    await p.goto(path);
    return p;
  }
  const tv = await open("/tv", 1280, 720);
  const { code } = await (await request.get("/api/bootstrap")).json();
  const phones: Page[] = [];
  for (const [i, w] of [320, 375, 390, 430].entries()) {
    const p = await open("/play?room=" + code, w, [568, 667, 844, 932][i]);
    await p
      .locator("input")
      .last()
      .fill("Игрок " + (i + 1));
    await click(p, "Аватар " + (i + 1));
    await click(p, "Войти в игру");
    await expect(p.locator(".games")).toBeVisible();
    phones.push(p);
  }
  const host = phones[0];
  const shot = async (p: Page, name: string) => {
    await p.screenshot({
      path: testInfo.outputPath(name + ".png"),
      fullPage: true,
      animations: "disabled",
    });
  };
  await shot(tv, "lobby");
  async function jump(seconds: number) {
    expect((await request.post("/test/advance/" + seconds)).ok()).toBeTruthy();
  }
  for (const n of [2, 3, 4]) {
    console.log("sync", n);
    await host.locator("[data-game=sync]").click();
    await click(host, "Выбрать по голосам");
    await Promise.all(
      phones.map((p, i) => click(p, i < n ? "Играю" : "Пропускаю")),
    );
    await expect(host.getByText("Начать раунд", { exact: true })).toBeEnabled();
    await click(host, "Начать раунд");
    await expect(tv.locator(".count")).toBeVisible();
    await jump(3);
    for (let i = 0; i < 5; i++) {
      const active = phones.slice(0, n);
      await expect(tv.getByText("Что есть у всех?")).toBeVisible();
      const cards = await Promise.all(
        active.map(async (p) => {
          await expect(p.locator(".play")).toHaveAttribute("data-step", String(i+1));
          await expect(p.locator(".play")).toHaveAttribute("data-stage","active");
          await expect(p.locator(".grid .symbol")).toHaveCount(4);
          return p.locator(".grid .symbol").allTextContents();
        }),
      );
      console.log("Задание", i + 1);
      const answer = cards[0]
        .find((x) => cards.every((c) => c.includes(x)))!
        .trim();
      await Promise.all(active.map((p) => click(p, answer)));
      if (n === 2 && i === 0) {
        await shot(tv, "sync");
        await shot(host, "phone");
        await click(host, "Пауза");
        await phones[1].reload();
        await expect(phones[1].getByText(/Время остановлено/)).toBeVisible();
        await expect(host.getByText(/Время остановлено/)).toBeVisible();
        await click(host, "Продолжить");
        await expect(tv.locator(".count")).toBeVisible();
        await jump(3);
        await expect(phones[1].locator(".selected")).toContainText(answer);
      }
      await Promise.all(
        active.map((p) =>
          expect(p.locator(".grid .selected")).toContainText(answer),
        ),
      );
      await Promise.all(active.map((p) => click(p, "Подтвердить выбор")));
      await expect(tv.getByText("Замок открыт!")).toBeVisible();
      await Promise.all(active.map(p=>expect(p.locator(".play")).toHaveAttribute("data-stage","reveal")));
      await jump(1.6);
    }
    await expect(tv.getByText("Идеально!")).toBeVisible();
    await click(host, "Выбрать игру");
  }
  for (const id of [
    "news",
    "memory",
    "photo",
    "creature",
    "factory",
    "potion",
    "treasure",
  ]) {
    for (const n of [2, 3, 4]) {
      console.log(id, n);
      await host.locator("[data-game=" + id + "]").click();
      await click(host, "Выбрать по голосам");
      await Promise.all(
        phones.map((p, i) => click(p, i < n ? "Играю" : "Пропускаю")),
      );
      await expect(
        host.getByText("Начать раунд", { exact: true }),
      ).toBeEnabled();
      await click(host, "Начать раунд");
      await expect(tv.locator(".count")).toBeVisible();
      await jump(3);
      await expect(tv.locator(".play")).toBeVisible();
      const active = phones.slice(0, n);
      if (n === 2) {
        await shot(tv, id);
        await shot(host, id + "-phone");
      }
      if (id === "news" || id === "creature") {
        await Promise.all(
          active.map(async (p) => {
            await expect(p.locator(".part").first()).toBeVisible();
            for (const section of await p.locator(".play section").all())
              await section.locator(".part").first().click();
            await click(p, "Готово");
          }),
        );
        await expect(tv.locator(".stage h1")).toBeVisible();
        if (n === 2) await shot(tv, id + "-reveal");
      } else if (id === "memory") {
        await jump(18);
        await Promise.all(
          active.map(async (p) => {
            await p.locator(".board button:enabled").first().click();
            await p.locator(".mini button").first().click();
            await expect(p.locator(".board .symbol")).toHaveCount(1);
            await click(p, "Подтвердить");
          }),
        );
        await expect(tv.getByText("Вот как было")).toBeVisible();
      } else if (id === "photo") {
        await Promise.all(
          active.map(async (p) => {
            await p.locator(".grid button").first().click();
            await p.getByRole("button", { name: /Фиксировать/ }).click();
          }),
        );
        await expect(tv.locator(".studio h2")).not.toContainText("Кадр");
      }
      if (id === "treasure") {
        await Promise.all(
          active.map((p) =>
            p.locator(".tr-sector-grid button[data-hint=true]").first().click(),
          ),
        );
        await expect(
          tv.locator(
            ".tr-sector-grid [data-kind=coin],.tr-sector-grid [data-kind=gem],.tr-sector-grid [data-kind=relic]",
          ),
        ).toHaveCount(n);
      } else if (id === "factory") {
        await Promise.all(
          active.map(async (p) => {
            const before = await p
              .locator(".factory-task")
              .getAttribute("data-task");
            await click(p, await p.locator(".factory-target").innerText());
            await expect(p.locator(".factory-task")).not.toHaveAttribute(
              "data-task",
              before!,
            );
          }),
        );
      } else if (id === "potion") {
        await Promise.all(
          active.map(async (p) => {
            await p.locator("[data-pot=A] button:enabled").first().click();
            await p
              .locator(".potion-options")
              .getByRole("button", {
                name: await p.locator(".potion-target").innerText(),
                exact: true,
              })
              .click();
          }),
        );
        await expect(tv.locator(".potion-total")).toContainText("1");
      }
      await jump(600);
      await expect(tv.locator(".results")).toBeVisible();
      await click(host, "Выбрать игру");
    }
  }
  expect(errors).toEqual([]);
  for (const p of phones.reverse()) {
    p.once("dialog", (d) => d.accept());
    await click(p, "Выйти");
    await expect(p.getByText("Войти в игру")).toBeVisible();
  }
});
