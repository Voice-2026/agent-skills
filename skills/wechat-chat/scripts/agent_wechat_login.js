#!/usr/bin/env node
"use strict";

const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
const { execFileSync, spawn } = require("child_process");

const HOST = "127.0.0.1";
const DEFAULT_SERVER_URL = "http://127.0.0.1:6174";
const DEFAULT_TIMEOUT_MS = 300_000;
const TOKEN_PATH = path.join(os.homedir(), ".config", "agent-wechat", "token");
const pageKey = crypto.randomBytes(18).toString("hex");

let finalExitCode = null;
let latestEvent = { type: "status", message: "正在生成二维码…" };
const eventStreams = new Set();

function fail(message) {
  console.error(`error: ${message}`);
  process.exit(2);
}

function readToken() {
  const fromEnvironment = process.env.AGENT_WECHAT_TOKEN?.trim();
  if (fromEnvironment) return fromEnvironment;
  try {
    const token = fs.readFileSync(TOKEN_PATH, "utf8").trim();
    if (token) return token;
  } catch {
    // Report one generic error below without exposing the token path contents.
  }
  fail("agent-wechat authentication token is unavailable");
}

function findQrModules() {
  let wxPath;
  try {
    wxPath = execFileSync("which", ["wx"], { encoding: "utf8" }).trim();
  } catch {
    fail("wx CLI is not installed or is not on PATH");
  }
  if (!wxPath) fail("wx CLI is not installed or is not on PATH");

  const cliEntry = fs.realpathSync(wxPath);
  const nodeModules = path.resolve(path.dirname(cliEntry), "..", "..", "..");
  try {
    return {
      QRCode: require(path.join(nodeModules, "qrcode-terminal", "vendor", "QRCode")),
      errorLevel: require(
        path.join(nodeModules, "qrcode-terminal", "vendor", "QRCode", "QRErrorCorrectLevel")
      ).L,
    };
  } catch {
    fail("the wx CLI QR encoder is unavailable; reinstall the pinned CLI package");
  }
}

function qrSvg(payload, QRCode, errorLevel) {
  const qr = new QRCode(-1, errorLevel);
  qr.addData(payload);
  qr.make();
  const quietZone = 4;
  const moduleCount = qr.getModuleCount();
  const size = moduleCount + quietZone * 2;
  const cells = [];

  for (let row = 0; row < moduleCount; row += 1) {
    for (let column = 0; column < moduleCount; column += 1) {
      if (qr.isDark(row, column)) {
        cells.push(`M${column + quietZone} ${row + quietZone}h1v1h-1z`);
      }
    }
  }

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}"`,
    ` role="img" aria-label="微信登录二维码" shape-rendering="crispEdges">`,
    `<rect width="${size}" height="${size}" fill="#fff"/>`,
    `<path d="${cells.join("")}" fill="#111827"/>`,
    "</svg>",
  ].join("");
}

const page = `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>微信登录</title>
  <style>
    * { box-sizing: border-box; }
    html, body { min-height: 100%; }
    body {
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      background: #f4f6f8;
      color: #111827;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    main {
      width: min(88vw, 360px);
      padding: 34px 32px 30px;
      border: 1px solid rgba(17, 24, 39, .06);
      border-radius: 20px;
      background: #fff;
      box-shadow: 0 18px 48px rgba(17, 24, 39, .08);
      text-align: center;
    }
    h1 { margin: 0 0 24px; font-size: 20px; font-weight: 650; }
    #visual {
      width: 280px;
      height: 280px;
      max-width: 100%;
      margin: 0 auto;
      display: grid;
      place-items: center;
      border-radius: 12px;
      background: #fff;
      overflow: hidden;
    }
    #visual svg { display: block; width: 100%; height: 100%; }
    .spinner {
      width: 30px;
      height: 30px;
      border: 3px solid #e5e7eb;
      border-top-color: #07c160;
      border-radius: 50%;
      animation: spin .8s linear infinite;
    }
    .success {
      width: 74px;
      height: 74px;
      display: grid;
      place-items: center;
      border-radius: 50%;
      background: #07c160;
      color: #fff;
      font-size: 42px;
      line-height: 1;
    }
    #status { margin: 22px 0 0; min-height: 22px; color: #6b7280; font-size: 14px; }
    #status.error { color: #dc2626; }
    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
  <main>
    <h1>微信扫码登录</h1>
    <div id="visual"><span class="spinner" aria-label="正在加载"></span></div>
    <p id="status">正在生成二维码…</p>
  </main>
  <script>
    const visual = document.getElementById("visual");
    const status = document.getElementById("status");
    const stream = new EventSource("./events");
    stream.onmessage = ({ data }) => {
      const event = JSON.parse(data);
      status.classList.toggle("error", event.type === "error" || event.type === "timeout");
      if (event.type === "qr") {
        visual.innerHTML = event.svg;
        status.textContent = "请使用微信扫一扫";
      } else if (event.type === "phone_confirm") {
        status.textContent = "请在手机上确认登录";
      } else if (event.type === "success") {
        visual.innerHTML = '<span class="success">✓</span>';
        status.textContent = "登录成功";
        stream.close();
      } else if (event.type === "timeout") {
        status.textContent = "二维码已失效，请重新登录";
        stream.close();
      } else if (event.type === "error") {
        status.textContent = event.message || "登录失败";
        stream.close();
      } else if (event.message) {
        status.textContent = event.message;
      }
    };
  </script>
</body>
</html>`;

function writeEvent(response, event) {
  response.write(`data: ${JSON.stringify(event)}\n\n`);
}

function broadcast(event) {
  latestEvent = event;
  for (const response of eventStreams) writeEvent(response, event);
}

function finish(code, delayMs = 1800) {
  if (finalExitCode !== null) return;
  finalExitCode = code;
  setTimeout(() => {
    for (const response of eventStreams) response.end();
    server.close(() => process.exit(code));
  }, delayMs);
}

const server = http.createServer((request, response) => {
  const requestUrl = new URL(request.url, `http://${HOST}`);
  const pagePath = `/${pageKey}/`;
  if (requestUrl.pathname === pagePath) {
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "Content-Security-Policy": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
      "Referrer-Policy": "no-referrer",
      "X-Content-Type-Options": "nosniff",
    });
    response.end(page);
    return;
  }
  if (requestUrl.pathname === `${pagePath}events`) {
    response.writeHead(200, {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-store",
      Connection: "keep-alive",
    });
    eventStreams.add(response);
    writeEvent(response, latestEvent);
    request.on("close", () => eventStreams.delete(response));
    return;
  }
  response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  response.end("Not found");
});

function openBrowser(url) {
  const command = process.platform === "darwin" ? "open" : "xdg-open";
  try {
    spawn(command, [url], { detached: true, stdio: "ignore" }).unref();
    console.log("已打开简洁微信登录二维码页面");
  } catch {
    console.log(`请在本机浏览器打开：${url}`);
  }
}

const token = readToken();
const { QRCode, errorLevel } = findQrModules();
const agentUrl = new URL(process.env.AGENT_WECHAT_URL || DEFAULT_SERVER_URL);
agentUrl.protocol = agentUrl.protocol === "https:" ? "wss:" : "ws:";
agentUrl.pathname = "/api/ws/login";
agentUrl.search = new URLSearchParams({
  timeoutMs: String(DEFAULT_TIMEOUT_MS),
  newAccount: "false",
  token,
}).toString();

server.listen(0, HOST, () => {
  const address = server.address();
  const pageUrl = `http://${HOST}:${address.port}/${pageKey}/`;
  openBrowser(pageUrl);

  const socket = new WebSocket(agentUrl);
  socket.addEventListener("message", ({ data }) => {
    try {
      const event = JSON.parse(typeof data === "string" ? data : String(data));
      if (event.type === "qr") {
        const qrPayload = event.qrBinaryData
          ? Buffer.from(event.qrBinaryData).toString("utf8")
          : event.qrData;
        broadcast({ type: "qr", svg: qrSvg(qrPayload, QRCode, errorLevel) });
      } else if (event.type === "phone_confirm") {
        broadcast({ type: "phone_confirm" });
      } else if (event.type === "login_success") {
        broadcast({ type: "success" });
        socket.close();
        finish(0);
      } else if (event.type === "login_timeout") {
        broadcast({ type: "timeout" });
        socket.close();
        finish(2);
      } else if (event.type === "error") {
        broadcast({ type: "error", message: "登录失败，请重试" });
        socket.close();
        finish(2);
      } else if (event.type === "status") {
        broadcast({ type: "status", message: "正在准备微信登录…" });
      }
    } catch {
      broadcast({ type: "error", message: "无法处理登录状态" });
      socket.close();
      finish(2);
    }
  });
  socket.addEventListener("error", () => {
    broadcast({ type: "error", message: "无法连接微信登录服务" });
    finish(2);
  });
  socket.addEventListener("close", () => {
    if (finalExitCode === null) {
      broadcast({ type: "error", message: "微信登录连接已关闭" });
      finish(2);
    }
  });
});

process.on("SIGINT", () => {
  broadcast({ type: "error", message: "登录已取消" });
  finish(130, 100);
});
