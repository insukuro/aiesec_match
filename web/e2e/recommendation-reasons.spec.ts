import { expect, test } from "@playwright/test";
import type { RecItem } from "../src/shared/api/types";

const item: RecItem = {
  rank: 1,
  score: 0.6,
  label: "good",
  family: { family_key: null, siblings_count: 0 },
  opportunity: {
    opportunity_id: 1,
    title: "Стажировка по аналитике",
    family_key: null,
    programme: { id: 8, kind: "talent", name: "Global Talent" },
    place: { country_code: "TR", country_name: "Турция", lc_id: 1, lc_name: "Измир", location: "Измир" },
    organisation_name: null,
    capacity: { openings: 2, available_openings: 2, applicants_count: 0, accepted_count: 0 },
    duration_weeks: 8,
    cost: null,
    requirements: [],
    date_opened: null,
    applications_close_date: null,
    earliest_start_date: null,
    latest_end_date: null,
    is_open: true,
    updated_at: "2026-12-11T00:00:00Z",
  },
  reasons: [
    { code: "cost_unknown", polarity: "neutral", weight: 0, text: "Взнос не указан." },
    { code: "duration_comparison", polarity: "positive", weight: 0.08, text: "Длительность подходит." },
    { code: "skill_matched", polarity: "positive", weight: 0.2, text: "Совпали навыки аналитики." },
    { code: "start_comparison", polarity: "negative", weight: 0.1, text: "Старт позже желаемого." },
    { code: "skill_missing", polarity: "negative", weight: 0.15,
      text: "Навыки — в анкете не отмечено 2 из 5. Creativity, Negotiation." },
    { code: "fit_evidence", polarity: "neutral", weight: 0, text: "Есть данные по четырём критериям." },
  ],
};

test("Объяснения сгруппированы, отсортированы по весу и показаны целиком", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("access_token", "qa"));
  await page.route("**/api/v1/me", (route) => route.fulfill({ json: { has_profile: true, consents: [] } }));
  await page.route("**/api/v1/meta/consents", (route) => route.fulfill({ json: { consents: [] } }));
  await page.route("**/api/v1/profiles/me", (route) => route.fulfill({ status: 404, json: {} }));
  await page.route("**/api/v1/recommendations/latest", (route) => route.fulfill({
    json: {
      programme_prior: ["talent"],
      groups: [{ programme_kind: "talent", items: [item] }],
    },
  }));
  await page.goto("/results");

  const card = page.getByRole("article");
  await expect(card.getByText("6 пояснений", { exact: true })).toBeVisible();
  await card.getByText("Подробнее о подборе", { exact: true }).click();
  await expect(card.getByRole("heading", { level: 4 })).toHaveText(["Совпало", "Нейтрально", "Что проверить"]);

  const positive = card.getByRole("region", { name: "Совпало", exact: true });
  const neutral = card.getByRole("region", { name: "Нейтрально", exact: true });
  const negative = card.getByRole("region", { name: "Что проверить", exact: true });
  await expect(positive.getByRole("listitem")).toHaveText([/Совпали навыки аналитики/, /Длительность подходит/]);
  await expect(neutral.getByRole("listitem")).toHaveText([/Взнос не указан/, /Есть данные по четырём критериям/]);
  await expect(negative.getByRole("listitem")).toHaveText([
    /2 из 5\. Creativity, Negotiation\./,
    /Старт позже желаемого/,
  ]);
  await expect(positive.getByRole("listitem").first()).toHaveCSS("color", "rgb(8, 122, 61)");
  await expect(negative.getByRole("listitem").first()).toHaveCSS("color", "rgb(156, 42, 36)");
  await expect(card.getByRole("listitem")).toHaveCount(item.reasons.length);
});

test("В рекомендациях, деталях и избранном синие только совпавшие требования", async ({ page }) => {
  const requirements = [
    { kind: "study_level", constant_id: 10785, name: "Bachelor", option: null },
    { kind: "study_level", constant_id: 10782, name: "High School", option: null },
    { kind: "study_level", constant_id: 10783, name: "Associate Degree", option: null },
    { kind: "language", constant_id: 10018, name: "English", option: "required" },
    { kind: "language", constant_id: 10024, name: "German", option: "required" },
    { kind: "skill", constant_id: 10162, name: "Language Teaching", option: "preferred" },
    { kind: "skill_development", constant_id: 10162, name: "Teaching practice", option: "skill_development" },
    { kind: "background", constant_id: 11289, name: "Languages", option: "required" },
    { kind: "nationality", constant_id: 10463, name: "Russia", option: "preferred" },
  ].map((requirement) => ({ ...requirement, parent_name: null }));
  const opportunity = { ...item.opportunity, requirements, family: item.family };
  await page.addInitScript(() => localStorage.setItem("access_token", "qa"));
  await page.route("**/api/v1/me", (route) => route.fulfill({ json: { has_profile: true, consents: [] } }));
  await page.route("**/api/v1/meta/consents", (route) => route.fulfill({ json: { consents: [] } }));
  await page.route("**/api/v1/profiles/me", (route) => route.fulfill({ status: 404, json: {} }));
  await page.route("**/api/v1/profiles/me/requirement-matches", (route) => route.fulfill({
    json: { talent: {
      study_level: [10782, 10785, 10787], language: [10018], skill: [10162],
      background: [11289], nationality: [10463],
    } },
  }));
  await page.route("**/api/v1/recommendations/latest", (route) => route.fulfill({
    json: {
      programme_prior: ["talent"],
      groups: [{ programme_kind: "talent", items: [{ ...item, opportunity }] }],
    },
  }));
  await page.route("**/api/v1/opportunities/1", (route) => route.fulfill({ json: opportunity }));
  await page.route("**/api/v1/feedback", (route) => route.fulfill({ status: 204 }));
  await page.route("**/api/v1/feedback/liked?*", (route) => route.fulfill({ json: { items: [opportunity], total: 1 } }));

  for (const path of ["/results", "/opportunity/1", "/profile/favorites"]) {
    await page.goto(path);
    const chips = page.getByRole("group", { name: "Требования вакансии" });
    for (const name of ["Bachelor", "High School", "English", "Language Teaching", "Languages", "Russia"]) {
      await expect(chips.getByText(name, { exact: true })).toHaveCSS("background-color", "rgb(3, 126, 243)");
    }
    for (const name of ["Associate Degree", "German", "Teaching practice"]) {
      await expect(chips.getByText(name, { exact: true })).toHaveCSS("background-color", "rgb(255, 255, 255)");
    }
  }
});
