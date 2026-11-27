import { test, expect } from "@playwright/test";

// Control load/error timing without depending on the model CDN or a GPU.
test.beforeEach(async ({ page }) => {
  await page.route("**/assets/vendor/model-viewer.js", route => route.fulfill({
    contentType: "text/javascript",
    body: `customElements.define("model-viewer", class extends HTMLElement {
      availableAnimations = []; play() {} pause() {}
    });`
  }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/zh-Hans/");
});

test("failure leaves retry reachable and switching cancels stale viewer state", async ({ page }) => {
  const launch = page.locator("#hero-launch-3d");
  const viewer = page.locator("#hero-3d-mount model-viewer");
  const status = page.locator("#hero-stage-status");
  const tabs = page.getByRole("tablist").getByRole("tab");
  const names = await page.locator("#experience-data").evaluate(node =>
    JSON.parse(node.textContent).heroShowcase.map(item => item.name));
  for (const [index, name] of names.entries()) await expect(tabs.nth(index)).toHaveAccessibleName(name);
  await launch.click();
  await viewer.dispatchEvent("error");
  await expect(status).toHaveClass(/is-error/);
  await launch.click(); // Real hit test: the status must not intercept this click.
  await viewer.dispatchEvent("error");
  await tabs.nth(1).click();
  await expect(status).toBeHidden();
  await launch.click();
  const stale = await viewer.elementHandle();
  await tabs.nth(1).press("ArrowRight");
  await expect(tabs.nth(2)).toBeFocused();
  await expect(viewer).toHaveAttribute("alt", names[2]);
  await stale.evaluate(node => node.dispatchEvent(new Event("error")));
  await viewer.dispatchEvent("load");
  await expect(page.locator("#hero-inline-controls")).toBeVisible();
  await expect(status).toBeHidden();
  await expect(page.locator("#hero-caption-name")).toHaveText(names[2]);
});

test("the real GLB loader issues a fresh request after a failure", async ({ page }) => {
  await page.unroute("**/assets/vendor/model-viewer.js");
  const urls = [];
  await page.route("**/web-models/**", async route => {
    urls.push(new URL(route.request().url()));
    await route.abort();
  });
  const launch = page.locator("#hero-launch-3d");
  await launch.click();
  await expect(page.locator(".hero-stage-status.is-error")).toBeVisible();
  await launch.click();
  await expect.poll(() => urls.length).toBe(2);
  expect(urls[1].pathname).toBe(urls[0].pathname);
  expect(urls[1].searchParams.get("retry")).toBe("1");
});

test("mobile observation opens the selected stage without awarding completion", async ({ page }) => {
  const stage = page.locator("#lab-stage-card");
  const observe = page.locator(".lab-focus-btn");
  const hint = page.locator("#lab-earned-body");
  const initial = await hint.innerText();
  await observe.first().click();
  await page.locator("#lab-spin-3d").click();
  const stale = await page.locator("#lab-3d-mount model-viewer").elementHandle();
  await observe.nth(1).click();
  await expect(stage).toBeFocused();
  await expect(page.locator("#lab-stage-viewport")).toBeInViewport({ ratio: 0.95 });
  await expect(page.locator("#lab-open-detail")).toHaveAttribute("href", /asian-paddle-crab\/$/);
  await stale.evaluate(node => node.dispatchEvent(new Event("error")));
  await expect(page.locator("#lab-stage-status")).toBeHidden();
  await expect(hint).toHaveText(initial);
});
