import { expect, test } from "@playwright/test";

const run = {
  run_id: "new-run",
  state: "succeeded",
  programme_prior: ["talent"],
  groups: [{ programme_kind: "talent", total_candidates: 0, items: [] }],
};

test("Анкета сохраняет завершённые уровни и навык, затем запускает подбор", async ({ page }) => {
  let profile: Record<string, unknown> = {
    profile_version: 1,
    programmes: ["talent"],
    birth_date: "2000-05-10",
    nationality: "RU",
    study: { status: "postgraduate" },
    english_level: "C2",
    spheres: [],
  };
  await page.addInitScript(() => localStorage.setItem("access_token", "qa"));
  await page.route("**/api/v1/me", (route) => route.fulfill({ json: { has_profile: true, consents: [] } }));
  await page.route("**/api/v1/meta/consents", (route) => route.fulfill({ json: { consents: [] } }));
  const operations: string[] = [];
  await page.route("**/api/v1/profiles/me", async (route) => {
    if (route.request().method() === "PUT") {
      profile = { ...route.request().postDataJSON(), profile_version: 2 };
      operations.push("saved");
    }
    await route.fulfill({ json: profile });
  });
  let releaseMatching!: () => void;
  const pendingMatch = new Promise<void>((resolve) => { releaseMatching = resolve; });
  await page.route("**/api/v1/recommendations", async (route) => {
    operations.push("matching");
    await pendingMatch;
    await route.fulfill({ json: run });
  });
  await page.route("**/api/v1/recommendations/latest", (route) => route.fulfill({ json: run }));

  await page.goto("/profile/edit");
  await page.getByRole("button", { name: "Далее", exact: true }).click();
  await page.getByRole("checkbox", { name: "Бакалавриат", exact: true }).click();
  await page.getByRole("checkbox", { name: "Магистратура", exact: true }).click();
  await page.getByRole("button", { name: "Далее", exact: true }).click();

  await page.getByRole("checkbox", { name: "Образование", exact: true }).click();
  const suggestions = page.getByRole("group", { name: "Навыки по вашим интересам" });
  const teaching = suggestions.getByRole("checkbox", { name: "Language Teaching", exact: true });
  await expect(teaching).toBeVisible();
  await expect(teaching).not.toBeChecked();
  await teaching.click();
  await expect(teaching).toBeChecked();
  await page.getByRole("button", { name: "Далее", exact: true }).click();

  await page.getByRole("button", { name: "Сохранить анкету", exact: true }).click();
  const spinner = page.getByRole("status", { name: "Подбираем стажировки…" });
  await expect(spinner).toBeVisible();
  await expect(spinner).toHaveCSS("animation-name", "ui-spin");
  await expect(spinner).toHaveCSS("border-top-color", "rgb(3, 126, 243)");
  await expect.poll(() => operations).toEqual(["saved", "matching"]);
  await expect(page.getByText("Профиль сохранён")).toBeVisible();
  expect(profile.study).toEqual({ status: "postgraduate", completed_levels: ["bachelor", "master"] });
  expect(profile.skill_ids).toEqual(["10162"]);
  releaseMatching();
  await expect(page).toHaveURL(/\/results$/);

  await page.goto("/profile/edit");
  await page.getByRole("button", { name: "Далее", exact: true }).click();
  await expect(page.getByRole("checkbox", { name: "Бакалавриат", exact: true })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: "Магистратура", exact: true })).toBeChecked();
  await page.getByRole("button", { name: "Далее", exact: true }).click();
  await expect(teaching).toBeChecked();
});

test("Завершение первоначальной анкеты открывает рекомендации после сохранения", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("access_token", "qa"));
  await page.route("**/api/v1/me", (route) => route.fulfill({ json: { has_profile: false, consents: [] } }));
  await page.route("**/api/v1/meta/consents", (route) => route.fulfill({ json: { consents: [] } }));
  const profile = { programmes: ["talent"], study: { status: "master" }, english_level: "C2" };
  await page.route("**/api/v1/profiles/me", (route) => route.fulfill({ json: profile }));
  await page.route("**/api/v1/recommendations", (route) => route.fulfill({ json: run }));
  await page.route("**/api/v1/recommendations/latest", (route) => route.fulfill({ json: run }));

  await page.goto("/onboarding/3");
  const matchingRequest = page.waitForRequest((request) =>
    request.method() === "POST" && request.url().endsWith("/api/v1/recommendations"),
  );
  await page.getByRole("button", { name: "Сохранить анкету", exact: true }).click();
  await matchingRequest;
  await expect(page).toHaveURL(/\/results$/);
  await expect(page.getByRole("heading", { name: "Рекомендации" })).toBeVisible();
});
