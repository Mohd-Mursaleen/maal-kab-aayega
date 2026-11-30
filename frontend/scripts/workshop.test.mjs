import assert from "node:assert/strict";
import { test } from "node:test";
import { setTimeout as delay } from "node:timers/promises";
import { mountApp, until } from "./jsdom-app.mjs";

function workshopApi(options = {}) {
  const calls = [],
    writes = [];
  let snapshot = {
    messages: [
      {
        id: 1,
        chat_id: "owner",
        sender: "agent",
        text: "नमस्ते।",
        kind: "text",
      },
    ],
    pos: [],
    invoices: [],
    dispatch_requests: [],
    demo_today: "2026-11-29",
    goal: null,
    approval: null,
    live_voice: !!options.live,
  };
  let failNext = false,
    resolveNext;
  const steps = [
    {
      label: "Tell Munshi: five cupboards tomorrow",
      actor: "owner",
      text: "कल पाँच अलमारियाँ बनवानी हैं।",
    },
    { label: "Approve supplier enquiries", actor: "owner", text: "हाँ, पूछो।" },
  ];
  return {
    calls,
    writes,
    fail: () => {
      failNext = true;
    },
    release: () => resolveNext?.(),
    async handle(request) {
      const path = new URL(request.url).pathname.split("/").at(-1);
      const body =
        request.method === "GET" || path === "voice"
          ? null
          : await request.json();
      calls.push({
        path,
        body,
        method: request.method,
        header: request.headers.get("X-Munshi-Request"),
      });
      if (path === "voice")
        return Response.json({
          text: "कल पाँच अलमारियाँ बनवानी हैं।",
          confidence: options.lowConfidence ? 0.1 : 0.95,
          source: "whisper",
          sent: false,
        });
      if (path === "guide") return Response.json(steps);
      if (path === "session") return Response.json(snapshot);
      if (path === "reset") {
        writes.push({ path });
        snapshot = {
          ...snapshot,
          messages: snapshot.messages.slice(0, 1),
          approval: null,
        };
        return Response.json(snapshot);
      }
      if (path === "turn") {
        writes.push({ path, ...body });
        if (options.defer)
          await new Promise((resolve) => {
            resolveNext = resolve;
          });
        if (failNext) {
          failNext = false;
          return Response.json(
            { detail: "Network unavailable, try again" },
            { status: 503 },
          );
        }
        snapshot = {
          ...snapshot,
          messages: [
            ...snapshot.messages,
            {
              id: snapshot.messages.length + 1,
              chat_id: "owner",
              sender: "user",
              text: body.text,
              kind: "text",
            },
          ],
          approval: body.text.includes("अलमारियाँ")
            ? { kind: "initial" }
            : null,
        };
        return Response.json(snapshot);
      }
      return new Response(null, { status: 404 });
    },
  };
}
const button = (root, text) =>
  [...root.querySelectorAll("button")].find((node) =>
    node.textContent.includes(text),
  );
const mount = (api) => mountApp("/", { api, appModule: "/src/App.jsx" });
async function ready(app, mode = "Try it yourself") {
  button(app.root, mode).click();
  await until(() => app.root.querySelector(".chat-panel"));
}
function input(window, node, value) {
  const prototype =
    node.tagName === "TEXTAREA"
      ? window.HTMLTextAreaElement.prototype
      : window.HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(prototype, "value").set.call(node, value);
  node.dispatchEvent(new window.Event("input", { bubbles: true }));
}

test("public home is honest, shows accepted mascot and creates no session before a click", async () => {
  const api = workshopApi(),
    app = await mount(api);
  try {
    await until(() => api.calls.length);
    assert.match(app.root.textContent, /voice-first clerk/);
    assert.match(app.root.textContent, /No real WhatsApp messages/);
    assert.equal(
      app.root.querySelector("img.mascot").getAttribute("src"),
      "/brand/munshi.svg",
    );
    assert.deepEqual(
      api.calls.map((row) => row.path),
      ["guide"],
    );
    await ready(app);
    assert.equal(api.calls.find((row) => row.path === "session").header, "1");
    assert.match(app.root.textContent, /No supplier has been contacted/);
    assert.equal(
      app.root.querySelectorAll(".simulation-tools[open]").length,
      0,
    );
  } finally {
    await app.close();
  }
});

test("free chat preserves failed draft and retries identical request id once", async () => {
  const api = workshopApi(),
    app = await mount(api);
  try {
    await ready(app);
    const draft = app.root.querySelector("#owner-draft");
    input(app.window, draft, "कल पाँच अलमारियाँ बनवानी हैं।");
    await until(() => !button(app.root, "Send").disabled);
    api.fail();
    button(app.root, "Send").click();
    await until(() => app.root.querySelector("[role=alert]"));
    assert.equal(draft.value, "कल पाँच अलमारियाँ बनवानी हैं।");
    button(app.root, "Retry that action").click();
    await delay(20); // React commits the alert dismissal after the click.
    await until(
      () => !app.root.querySelector("[role=alert]") && draft.value === "",
    );
    assert.equal(api.writes.length, 2);
    assert.equal(api.writes[0].request_id, api.writes[1].request_id);
    assert.equal(app.root.querySelectorAll(".outgoing").length, 1);
    assert(button(app.root, "Yes, ask them"));
  } finally {
    await app.close();
  }
});

test("rapid double-click submits one guide action and advances only on success", async () => {
  const api = workshopApi({ defer: true }),
    app = await mount(api);
  try {
    await ready(app, "Watch guided demo");
    const next = button(app.root, "Tell Munshi:");
    next.click();
    next.click();
    await until(() => api.writes.length === 1);
    assert.match(app.root.textContent, /Guided demo · 1 \/ 2/);
    assert.equal(api.writes[0].actor, "owner");
    api.release();
    await until(() => app.root.textContent.includes("Guided demo · 2 / 2"));
    assert.equal(app.root.querySelectorAll(".outgoing").length, 1);
  } finally {
    await app.close();
  }
});

test("disabled live voice gives a clear keyless path without recording or sending", async () => {
  const api = workshopApi(),
    app = await mount(api);
  try {
    await ready(app);
    button(app.root, "Mic").click();
    await until(() => app.root.querySelector(".voice-note"));
    assert.match(
      app.root.querySelector(".voice-note").textContent,
      /Live transcription is off/,
    );
    assert.equal(api.writes.length, 0);
  } finally {
    await app.close();
  }
});

test("mic stops its native readonly stream, releases tracks and returns a reviewable draft only", async () => {
  const api = workshopApi({ live: true }),
    app = await mount(api);
  let stops = 0;
  try {
    await ready(app);
    const stream = { getTracks: () => [{ stop: () => stops++ }] };
    Object.defineProperty(app.window.navigator, "mediaDevices", {
      value: { getUserMedia: async () => stream },
      configurable: true,
    });
    app.window.MediaRecorder = class {
      constructor(value) {
        Object.defineProperty(this, "stream", { get: () => value });
        this.state = "inactive";
        this.mimeType = "audio/webm";
      }
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        this.ondataavailable({
          data: new Blob(["test"], { type: "audio/webm" }),
        });
        this.onstop();
      }
    };
    button(app.root, "Mic").click();
    await until(() => button(app.root, "Stop"));
    button(app.root, "Stop").click();
    await until(
      () =>
        app.root.querySelector("#owner-draft").value ===
        "कल पाँच अलमारियाँ बनवानी हैं।",
    );
    assert.equal(stops, 1);
    assert.equal(api.writes.length, 0);
    assert.match(
      app.root.querySelector(".voice-note").textContent,
      /Check the recognised words/,
    );
    assert.equal(api.calls.filter((row) => row.path === "voice").length, 1);
    assert(button(app.root, "Send"));
  } finally {
    await app.close();
  }
});

test("denied microphone permission keeps typing available and sends nothing", async () => {
  const api = workshopApi({ live: true }),
    app = await mount(api);
  try {
    await ready(app);
    Object.defineProperty(app.window.navigator, "mediaDevices", {
      value: {
        getUserMedia: async () => {
          throw Object.assign(new Error("denied"), { name: "NotAllowedError" });
        },
      },
      configurable: true,
    });
    app.window.MediaRecorder = class {};
    button(app.root, "Mic").click();
    await until(() =>
      app.root
        .querySelector(".voice-note")
        ?.textContent.includes("permission was denied"),
    );
    assert.equal(app.root.querySelector("#owner-draft").disabled, false);
    assert.equal(api.writes.length, 0);
  } finally {
    await app.close();
  }
});

test("reset is explicit and cancellation retains the visitor state", async () => {
  const api = workshopApi(),
    app = await mount(api);
  try {
    await ready(app);
    app.window.confirm = () => false;
    button(app.root, "Reset my demo").click();
    await delay(30);
    assert.equal(api.writes.length, 0);
    app.window.confirm = () => true;
    button(app.root, "Reset my demo").click();
    await until(() => api.writes.length === 1);
    assert.deepEqual(api.writes, [{ path: "reset" }]);
  } finally {
    await app.close();
  }
});

test("retry keeps the newer unsent draft instead of erasing it", async () => {
  const api = workshopApi(),
    app = await mount(api);
  try {
    await ready(app);
    const field = app.root.querySelector("#owner-draft");
    input(app.window, field, "Original question");
    await until(() => !button(app.root, "Send").disabled);
    api.fail();
    button(app.root, "Send").click();
    await until(() => app.root.querySelector('[role="alert"]'));
    input(app.window, field, "New unsent question");
    await delay(20);
    button(app.root, "Retry that action").click();
    await delay(20);
    await until(() => !app.root.querySelector('[role="alert"]'));
    assert.equal(field.value, "New unsent question");
    assert.deepEqual(
      api.writes.map((c) => c.text),
      ["Original question", "Original question"],
    );
  } finally {
    await app.close();
  }
});

test("recorder runtime error releases the mic and restores typing without a send", async () => {
  const api = workshopApi({ live: true }),
    app = await mount(api);
  let stopped = 0;
  const stream = { getTracks: () => [{ stop: () => stopped++ }] };
  Object.defineProperty(app.window.navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: async () => stream },
  });
  app.window.MediaRecorder = class {
    constructor(s) {
      Object.defineProperty(this, "stream", { get: () => s });
      this.state = "inactive";
      this.mimeType = "audio/webm";
    }
    start() {
      this.state = "recording";
      setTimeout(() => this.onerror?.({}), 5);
    }
    stop() {
      this.state = "inactive";
      this.onstop?.();
    }
  };
  try {
    await ready(app);
    button(app.root, "Mic").click();
    await until(() => /Recording failed/.test(app.root.textContent));
    assert.ok(stopped > 0);
    assert.equal(app.root.querySelector("textarea").disabled, false);
    assert.equal(
      api.calls.filter((c) => ["turn", "voice"].includes(c.path)).length,
      0,
    );
  } finally {
    await app.close();
  }
});
