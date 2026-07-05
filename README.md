# 第一銀行信用卡郵件自動解析

自動抓取 Gmail 中的第一銀行信用卡消費通知，解析交易記錄並寫入標準化 CSV（UTF-8 BOM，Excel 可直接開啟）。

## 目錄

1. [前置需求](#1-前置需求)
2. [初始化專案](#2-初始化專案)
3. [Google Cloud OAuth 申請（首次）](#3-google-cloud-oauth-申請首次)
4. [第一階段：用本機 .eml 測試解析](#4-第一階段用本機-eml-測試解析)
5. [第二階段：串接 Gmail 自動抓信](#5-第二階段串接-gmail-自動抓信)
6. [第三階段：排程自動執行](#6-第三階段排程自動執行)
7. [檔案說明](#7-檔案說明)
8. [CSV 欄位 Schema](#8-csv-欄位-schema)
9. [疑難排解](#9-疑難排解)

---

## 1. 前置需求

- Windows 10/11（排程功能需 Windows）
- Python 3.10+
- 一個 Gmail 帳號（用於接收第一銀行通知信）
- 一個 Google Cloud 帳號（免費）

## 2. 初始化專案

```powershell
# 進入專案目錄
cd D:\codex-project

# 建立虛擬環境（只需一次）
python -m venv .venv

# 安裝必要套件
.venv\Scripts\pip install beautifulsoup4 google-api-python-client google-auth-httplib2 google-auth-oauthlib
```

## 3. Google Cloud OAuth 申請（首次）

> 此步驟只需做一次，用於取得 `credentials.json`，讓程式有權限讀取你的 Gmail。

### 3.1 建立專案

1. 開啟 https://console.cloud.google.com/
2. 頂端下拉選單 → **新增專案**
3. 名稱填 `FirstBank-Gmail-Fetch`（或任意名稱）→ **建立**
4. 確認左上方選中的是你剛建的專案

### 3.2 啟用 Gmail API

1. 左側導覽列 → **API 和服務** → **程式庫**
2. 搜尋 **Gmail API** → 點進去 → **啟用**

### 3.3 建立 OAuth 同意畫面

1. 左側 **API 和服務** → **OAuth 同意畫面**
2. User Type 選 **外部** → **建立**
3. 填寫以下欄位：
   - 應用程式名稱：`FirstBank Gmail Fetch`
   - 使用者支援電子郵件：你的 Gmail
   - 開發者聯絡資訊：你的 Gmail
4. 下一步 → **新增或移除範圍**
5. 搜尋 `gmail.modify` → 勾選 `.../auth/gmail.modify` → **更新** → 下一步
6. **測試使用者** → **新增使用者** → 輸入你的 Gmail → 下一步
7. 回到儀表板

### 3.4 下載憑證

1. 左側 **API 和服務** → **憑證**
2. 點 **+ 建立憑證** → **OAuth 用戶端 ID**
3. 應用程式類型：**桌面應用程式**
4. 名稱：`Desktop Client 1`
5. 點 **建立**
6. 跳出視窗 → 點 **下載 JSON**
7. 把下載的檔案放到專案根目錄，**重新命名為 `credentials.json`**

> 完成後根目錄會有 `D:\codex-project\credentials.json`。

---

## 4. 第一階段：用本機 .eml 測試解析

> 先用你收到的實際郵件（.eml 檔）測試解析器是否能正確取出交易。

### 4.1 取得一封通知信

- 到 Gmail 找到一封第一銀行的「信用卡消費彙整通知」
- 打開郵件 → 右上角三個點 → **下載郵件**（會得到 `.eml` 檔）
- 把 `.eml` 檔放到專案根目錄

### 4.2 執行解析

```powershell
.venv\Scripts\python scripts\parse_firstbank_eml.py 第一銀行信用卡消費彙整通知2026_06_02.eml --message-id test001
```

### 4.3 檢查結果

用 Excel 或記事本打開 `transactions.csv`，確認交易記錄是否正確。

```powershell
notepad transactions.csv
```

**預期輸出範例**（實際內容取決於信件內容）：

```
message_id,card_name,last4,card_role,auth_date,auth_time,region,amount,currency,vendor
test001,VISA菁英御璽卡,4981,主卡,2026/05/30,12:41,TW,730.00,TWD,LINEPAY
test001,VISA菁英御璽卡,4981,主卡,2026/05/30,15:38,TW,110.00,TWD,美好食代股份有限公司
```

### 4.4 重複測試

- 如果你有多封不同時期的通知信，可以通通測試一遍
- 不同銀行或不同格式的郵件也可以提供給我增強對應規則

---

## 5. 第二階段：串接 Gmail 自動抓信

> 讓程式自動登入你的 Gmail，找到第一銀行的通知信，下載並解析。

### 5.1 確保 credentials.json 已就位

確認專案根目錄已有 `credentials.json`（從第 3 步取得）。

### 5.2 首次執行（互動授權）

```powershell
.venv\Scripts\python scripts\fetch_and_parse_gmail.py
```

- 第一次執行會彈出瀏覽器，要求你登入 Gmail 並授權
- 授權完成後，根目錄會自動產生 `token.json`（憑證快取，後續不需再授權）
- 程式會自動：
  1. 搜尋 `from:firstbank.com.tw subject:信用卡` 的郵件
  2. 下載尚未處理的郵件
  3. 解析後寫入 `transactions.csv`
  4. 將郵件標為已讀，並加上 Label「Processed」

> 如果從未建立過「Processed」Label，程式會自動幫你建立。

### 5.3 自訂搜尋條件（選用）

```powershell
.venv\Scripts\python scripts\fetch_and_parse_gmail.py --query "from:firstbank.com.tw after:2026/01/01"
```

### 5.4 日常執行

- 往後直接執行上述命令即可，不需要再授權
- 已處理過的郵件（記錄在 `.processed_message_ids`）不會重複解析

---

## 6. 第三階段：排程自動執行

> 設定 Windows 每週自動執行一次，完全無人化。

### 6.1 以系統管理員開啟 PowerShell

- 按 `Win + X` → **Windows PowerShell (系統管理員)**
- 或搜尋 `PowerShell` → 右鍵 → **以系統管理員身分執行**

### 6.2 執行安裝腳本

```powershell
cd D:\codex-project
.\scripts\install_windows_task.ps1
```

預設排程：
- 時間：每週三 17:00
- 工作名稱：`FirstBank_GmailFetch`
- 執行命令：`python scripts/fetch_and_parse_gmail.py`

### 6.3 自訂排程時間（選用）

編輯 `scripts\install_windows_task.ps1`，修改開頭的變數：

```powershell
$TaskName   = "FirstBank_GmailFetch"
$DayOfWeek  = "WED"       # MON, TUE, WED, THU, FRI, SAT, SUN
$StartTime  = "17:00"     # 24 小時制
```

儲存後重新執行安裝腳本即可更新。

### 6.4 驗證排程

- 按 `Win + R` → 輸入 `taskschd.msc` → Enter
- 左側選 **工作排程器程式庫**
- 應該可以看到 `FirstBank_GmailFetch`

---

## 7. 檔案說明

| 檔案 | 說明 |
|---|---|
| `scripts/parse_firstbank_eml.py` | 解析單一 .eml 檔，將交易 append 到 transactions.csv |
| `scripts/fetch_and_parse_gmail.py` | 用 Gmail API 抓信、下載 .eml、呼叫解析器、標記已讀 |
| `scripts/migrate_transactions.py` | 將舊版 transactions.csv 轉換為新 schema |
| `scripts/install_windows_task.ps1` | 建立 Windows Scheduled Task |
| `transactions.csv` | 主資料檔（UTF-8 BOM） |
| `credentials.json` | Google Cloud OAuth 憑證（**請勿上傳公開 repo**） |
| `token.json` | OAuth 快取（第一次授權後自動產生，**請勿上傳公開 repo**） |
| `.processed_message_ids` | 已處理過的 Gmail message ID 列表（自動管理） |
| `migration_debug.csv` | 無法自動對應的舊交易列（人工檢查用） |

---

## 8. CSV 欄位 Schema

| 欄位 | 範例 | 說明 |
|---|---|---|
| `message_id` | `test001` | Gmail 郵件 ID 或用 `--message-id` 自訂 |
| `card_name` | VISA菁英御璽卡 | 信用卡名稱 |
| `last4` | 4981 | 卡號後 4 碼 |
| `card_role` | 主卡 | 主卡或附卡 |
| `auth_date` | 2026/05/30 | 授權日期 |
| `auth_time` | 12:41 | 授權時間 |
| `region` | TW | 授權地區代碼 |
| `amount` | 730.00 | 授權金額（小數點兩位） |
| `currency` | TWD | 幣別（預設 TWD） |
| `vendor` | LINEPAY | 商店名稱 |

---

## 9. 疑難排解

| 問題 | 解法 |
|---|---|
| Excel 開啟 CSV 亂碼 | 本專案輸出已使用 UTF-8 BOM，理論上應正常。若仍亂碼，用記事本打開確認檔頭是否為 `EF BB BF` |
| Gmail 授權錯誤 | 首次務必以互動模式執行 `fetch_and_parse_gmail.py`（會彈瀏覽器） |
| 找不到郵件 | 先手動到 Gmail 確認是否有來自 `firstbank.com.tw` 的信用卡通知信 |
| 排程沒有執行 | 到工作排程器檢查 `FirstBank_GmailFetch` 的觸發條件與使用者權限 |
| 解析結果缺欄位 | 提供該封信件的 `.eml` 檔給我，我會加強對應規則 |
