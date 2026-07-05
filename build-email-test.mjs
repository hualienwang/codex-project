import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const rows = [
  {
    subject: "新北國小 60 週年校慶園遊會留言",
    name: "林晨安",
    email: "chenan.lin.test@example.com",
    message: "測試留言 1：祝新北國小 60 週年校慶園遊會順利熱鬧，孩子們玩得開心！",
  },
  {
    subject: "新北國小 60 週年校慶園遊會留言",
    name: "張語晴",
    email: "yuqing.zhang.test@example.com",
    message: "測試留言 2：期待 24 班園遊會和校友音樂會，祝活動圓滿成功！",
  },
  {
    subject: "新北國小 60 週年校慶園遊會留言",
    name: "王文龍",
    email: "w638897a@gmail.com",
    message: "生日快樂",
  },
];

const workbook = Workbook.create();
const sheet = workbook.worksheets.add("Email Test");
sheet.showGridLines = false;

sheet.getRange("A1:D1").values = [["subject", "name", "email", "message"]];
sheet.getRange("A2:D4").values = rows.map((row) => [
  row.subject,
  row.name,
  row.email,
  row.message,
]);

sheet.getRange("A1:D1").format = {
  fill: "#1F4E79",
  font: { bold: true, color: "#FFFFFF" },
};
sheet.getRange("A1:D4").format = {
  wrapText: true,
  verticalAlignment: "top",
};
sheet.getRange("A:A").format.columnWidthPx = 260;
sheet.getRange("B:B").format.columnWidthPx = 110;
sheet.getRange("C:C").format.columnWidthPx = 240;
sheet.getRange("D:D").format.columnWidthPx = 520;
sheet.getRange("1:1").format.rowHeightPx = 28;
sheet.getRange("2:4").format.rowHeightPx = 70;
sheet.freezePanes.freezeRows(1);
sheet.tables.add("A1:D4", true, "EmailMessages");

const outputPath = "D:/codex-project/email-test.xlsx";
await fs.mkdir("D:/codex-project", { recursive: true });
const preview = await workbook.render({
  sheetName: "Email Test",
  range: "A1:D4",
  scale: 1,
  format: "png",
});
await fs.writeFile("D:/codex-project/outputs/email-test-preview.png", new Uint8Array(await preview.arrayBuffer()));

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
});
console.log(errors.ndjson);

const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
console.log(outputPath);
