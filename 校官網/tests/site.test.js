const { readFile } = require("node:fs/promises");
const { test } = require("node:test");
const assert = require("node:assert/strict");

test("activity website includes required sections and assets", async () => {
  const html = await readFile("index.html", "utf8");

  assert.match(html, /2026 新北國小 60 週年校慶園遊會/);
  assert.match(html, /id="intro"/);
  assert.match(html, /id="program"/);
  assert.match(html, /id="message"/);
  assert.match(html, /assets\/logo\.svg/);
  assert.match(html, /assets\/gate-photo\.svg/);
});

test("message form is configured for Netlify Forms", async () => {
  const html = await readFile("index.html", "utf8");

  assert.match(html, /name="anniversary-message"/);
  assert.match(html, /data-netlify="true"/);
  assert.match(html, /netlify-honeypot="bot-field"/);
  assert.match(html, /name="form-name" value="anniversary-message"/);
  assert.match(html, /name="email" type="email"/);
  assert.match(html, /w638897a@gmail\.com/);
});
