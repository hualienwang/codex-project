# 新北國小 60 週年校慶園遊會官網

這是一個靜態活動官網，介紹「2026 新北國小 60 週年校慶園遊會」的活動資訊、流程亮點，並提供 Netlify Forms 留言表單收集來賓祝福。

## 專案內容

- `index.html`：主頁面，包含導覽列、主視覺、活動簡介、活動流程與留言表單。
- `thanks.html`：表單送出後的感謝頁。
- `styles.css`：網站版面、配色、響應式樣式與元件樣式。
- `assets/`：Logo、favicon、主視覺與活動亮點圖示。
- `tests/site.test.js`：使用 Node.js 內建測試工具檢查頁面必要內容與 Netlify Forms 設定。
- `netlify.toml`：Netlify 部署設定，將專案根目錄作為 publish 目錄。

## 本機預覽

這是純 HTML/CSS 專案，可以直接開啟 `index.html` 預覽。若想使用本機伺服器，可在專案根目錄執行：

```bash
python -m http.server 8123
```

接著開啟：

```text
http://localhost:8123
```

## 測試

專案使用 Node.js 內建的 test runner，不需要額外安裝套件。

```bash
npm test
```

測試會確認：

- 主頁包含活動標題、活動簡介、活動流程與留言表單區塊。
- Logo 與主視覺素材有被引用。
- 留言表單已設定 Netlify Forms、honeypot 防機器人欄位與 email 欄位。

## 部署

本專案已包含 `netlify.toml`：

```toml
[build]
  publish = "."
```

部署到 Netlify 時，將此資料夾連接為站台即可。Netlify 會從專案根目錄發布靜態檔案，並偵測 `index.html` 中的 `data-netlify="true"` 表單。

表單通知可在 Netlify 後台設定，將 `anniversary-message` 表單的新留言通知寄送到指定信箱。

## 表單欄位

留言表單名稱為 `anniversary-message`，目前包含：

- `name`：姓名
- `email`：Email
- `message`：祝福留言
- `bot-field`：Netlify honeypot 防機器人欄位

送出後會導向 `/thanks`，顯示 `thanks.html` 感謝頁。

## 維護建議

- 修改活動日期、地點或聯絡資訊時，請同步檢查 `index.html` 頁面文案與頁尾。
- 新增或替換圖片時，請放在 `assets/`，並確認 HTML 引用路徑正確。
- 調整表單欄位後，請同步更新 `tests/site.test.js` 的相關檢查。
