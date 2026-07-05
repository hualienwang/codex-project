Windows Scheduled Task 安裝說明

目的
- 每週三 (WED) 下午 17:00 自動執行 Gmail 抓信並解析的腳本：scripts/fetch_and_parse_gmail.py

前置作業
1. 在執行排程的 Windows 機器上安裝 Python 並把 python 加到 PATH。
2. 在 Google Cloud Console 建立 OAuth Desktop 憑證，下載 credentials.json，放到專案根目錄（與 scripts 同層）。
3. 本地互動授權一次：在 PowerShell 中執行
   python scripts/fetch_and_parse_gmail.py
   這會開啟瀏覽器要求授權，完成後會產生 token.json。

部署
1. 以系統管理員權限開啟 PowerShell，進到專案根目錄。
2. 執行：
   ./scripts/install_windows_task.ps1

變更排程
- 若要更改執行時間或星期，編輯 scripts/install_windows_task.ps1 內的 $DayOfWeek 與 $StartTime。

注意
- scheduled task 會以目前使用者建立（當使用者登入時可執行）。若需以系統帳戶或其他帳戶執行，可手動透過 Task Scheduler GUI 調整。
- 確保 credentials.json 與 token.json 放在專案根目錄，且 token.json 已由互動授權產生。
