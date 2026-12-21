import { expect, test } from '@playwright/test';

test.describe('Guided create templates', () => {
  test('generates an enclosure from template and shows field error for invalid input', async ({ page }) => {
    test.setTimeout(120_000);
    await page.goto('/app/create');

    await expect(page.getByRole('heading', { name: /Create from a template/i })).toBeVisible();
    await page.getByRole('button', { name: /Open-top enclosure/i }).click();

    // valid values
    await page.getByLabel('Length').fill('100');
    await page.getByLabel('Width').fill('60');
    await page.getByLabel('Height').fill('40');
    await page.getByLabel('Wall thickness').fill('2');
    await page.getByRole('button', { name: 'Generate', exact: true }).click();

    await expect(page.getByRole('heading', { name: /Generated enclosure/i })).toBeVisible({ timeout: 90_000 });
    await expect(page.getByText(/Validation:/i)).toBeVisible();
    await expect(page.getByRole('link', { name: /Download STL/i }).first()).toBeVisible();

    // invalid value shows inline field error
    await page.getByLabel('Length').fill('0');
    await page.getByRole('button', { name: 'Generate', exact: true }).click();
    await expect(page.getByText(/Length.*out of range|Length.*must be/i).first()).toBeVisible();
  });
});
