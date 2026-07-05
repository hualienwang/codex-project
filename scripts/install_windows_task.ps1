<#
Install a Windows Scheduled Task that runs the Gmail fetch-and-parse script weekly.

Usage (run in an elevated PowerShell prompt):
  ./scripts/install_windows_task.ps1

Options can be edited in the script variables below. The script will attempt to locate python on PATH.

Important: place credentials.json in the repository root and run fetch once interactively to generate token.json
before relying on the scheduled task.
#>

param()

Set-StrictMode -Version Latest

# --- Configuration ---
$TaskName = 'FirstBank_GmailFetch'
$DayOfWeek = 'WED'    # MON,TUE,WED,THU,FRI,SAT,SUN
$StartTime = '17:00'  # 24-hour hh:mm
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ScriptPath = Join-Path $RepoRoot 'scripts\fetch_and_parse_gmail.py'

Write-Host "Repo root: $RepoRoot"
if (-not (Test-Path $ScriptPath)) {
    Write-Error "Cannot find fetch script at $ScriptPath"
    exit 1
}

# find python executable
$python = & where.exe python 2>$null | Select-Object -First 1
if (-not $python) {
    Write-Error "python not found on PATH. Please install Python and ensure it's on PATH."
    exit 1
}
$python = $python.Trim()

$tr = "`"$python`" `"$ScriptPath`""

Write-Host "Will create scheduled task '$TaskName' to run: $tr on $DayOfWeek at $StartTime"

Write-Host "Creating task..."

# Use schtasks.exe to avoid interactive credential prompts. This creates a task for the current user
# that runs when the user is logged on.
$args = @('/Create', '/SC', 'WEEKLY', '/D', $DayOfWeek, '/TN', $TaskName, '/TR', $tr, '/ST', $StartTime, '/F')

$proc = Start-Process -FilePath schtasks.exe -ArgumentList $args -NoNewWindow -PassThru -Wait
if ($proc.ExitCode -eq 0) {
    Write-Host "Scheduled task '$TaskName' created." -ForegroundColor Green
    Write-Host "Please ensure credentials.json is present in the repository root and run the fetch script once interactively to complete OAuth setup." 
} else {
    Write-Error "schtasks.exe failed with exit code $($proc.ExitCode). Check your permissions and try running PowerShell as Administrator."
}
