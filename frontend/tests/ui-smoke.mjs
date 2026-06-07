const baseUrl = process.env.FRONTEND_BASE_URL ?? "http://127.0.0.1:3000";

const response = await fetch(baseUrl);
if (!response.ok) {
  throw new Error(`Failed to open frontend page: ${response.status}`);
}

const html = await response.text();
const requiredTexts = [
  "周末出游助手",
  "小团",
  "周末去哪吃喝玩？",
  "下午出门",
  "晚饭小聚",
  "轻松半日",
  "控制预算",
];

for (const text of requiredTexts) {
  if (!html.includes(text)) {
    throw new Error(`Missing required UI text: ${text}`);
  }
}

console.log("frontend smoke check passed");
