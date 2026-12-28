<# : Double-click this file on Windows to install Kitchen Table, to update it or to remove it. No administrator needed.
@echo off
title Kitchen Table
set "KT_FILE=%~f0"
set "KT_HERE=%~dp0"
set "KT_WHAT=%~1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-Expression ([IO.File]::ReadAllText($env:KT_FILE))" || pause & exit /b
#>
# From here on it is PowerShell (the 5.1 that comes with Windows), in plain ASCII.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"      # its progress bar makes downloads many times slower
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
$Source = "https://github.com/kitchentableos/kitchen-table-os/archive/refs/heads/main.zip"
$Uv = "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip"
$UvSum = "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"
$Root = Join-Path $env:LOCALAPPDATA "KitchenTable"
$App = Join-Path $Root "app"; $Py = Join-Path $Root "env\Scripts\python.exe"; $PyW = Join-Path $Root "env\Scripts\pythonw.exe"
$Links = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) | ForEach-Object { Join-Path $_ "Kitchen Table.lnk" }
$Listed = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\KitchenTable"

function Say($t) { Write-Host "  $t" }
function Step($t) { Write-Host ""; Write-Host "  $t" -ForegroundColor Cyan }
function Tell($what) {
    # python -m kitchen.desktop <what>, from the installed folder
    if (-not (Test-Path $Py) -or -not (Test-Path "$App\kitchen\desktop.py")) { return }
    Push-Location $App
    try { & $Py -m kitchen.desktop @what } finally { Pop-Location }
}
function Remove-Folder($p) {
    # A program that is just closing, or a virus scanner, can hold on to files for some seconds
    foreach ($try in 1..15) {
        if (-not (Test-Path $p)) { return }
        try { Remove-Item $p -Recurse -Force; return } catch { $why = $_.Exception.Message; Start-Sleep 1 }
    }
    throw "Windows still uses files in $p. Restart the computer, then do this again. ($why)"
}
function Get-App($to) {
    # Next to this file if it came with the whole folder, otherwise from the internet
    $from = $env:KT_HERE
    if (-not $from -or -not (Test-Path (Join-Path $from "kitchen\desktop.py")) -or -not (Test-Path (Join-Path $from "uv.lock"))) {
        $zip = Join-Path $Root "app.zip"; $un = Join-Path $Root "unpacked"
        try { Invoke-WebRequest $Source -OutFile $zip -UseBasicParsing } catch { throw "Kitchen Table could not be downloaded ($($_.Exception.Message)). Check the internet connection, or ask the person who told you about it." }
        if (Test-Path $un) { Remove-Item $un -Recurse -Force }
        Expand-Archive $zip $un
        $from = (Get-ChildItem $un -Directory | Select-Object -First 1).FullName
    }
    New-Item -ItemType Directory -Force $to | Out-Null
    foreach ($n in "kitchen", "vault-template", "docs", "pyproject.toml", "uv.lock", "start_quietly.py", "LICENSE", "THIRD-PARTY.md") { Copy-Item -LiteralPath (Join-Path $from $n) $to -Recurse -Force }
    Copy-Item -LiteralPath (Join-Path $from "Install Kitchen Table.cmd") (Join-Path $to "setup.cmd") -Force
    foreach ($n in "app.zip", "unpacked") { $p = Join-Path $Root $n; if (Test-Path $p) { Remove-Item $p -Recurse -Force } }
}
function Install {
    $again = Test-Path $Py
    Write-Host ""
    if ($again) { Say "Kitchen Table is already here. This updates it; your notes and settings stay." } else { Say "This installs Kitchen Table for you. It takes a few minutes and about 500 MB of disk space." }
    New-Item -ItemType Directory -Force "$Root\bin" | Out-Null
    Step "1 of 4  Getting Kitchen Table"
    $new = Join-Path $Root "app.new"; if (Test-Path $new) { Remove-Item $new -Recurse -Force }
    Get-App $new

    Step "2 of 4  Getting the tool that installs its parts"
    $exe = "$Root\bin\uv.exe"; $mark = "$Root\bin\uv.sum"
    if (-not (Test-Path $exe) -or -not (Test-Path $mark) -or (Get-Content $mark) -ne $UvSum) {
        $zip = "$Root\bin\uv.zip"
        Invoke-WebRequest $Uv -OutFile $zip -UseBasicParsing
        if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $UvSum) { Remove-Item $zip -Force; throw "The download was damaged. Run this again." }
        Expand-Archive $zip "$Root\bin" -Force; Remove-Item $zip -Force
        Set-Content $mark $UvSum -Encoding ASCII
    }

    Step "3 of 4  Installing. This is the long one, and many names scroll by"
    Tell @("stop")
    Remove-Folder $App
    Move-Item $new $App
    $env:UV_PYTHON_INSTALL_DIR = "$Root\python"; $env:UV_CACHE_DIR = "$Root\cache"; $env:UV_PROJECT_ENVIRONMENT = "$Root\env"
    $env:UV_NO_CONFIG = "1"; $env:UV_PYTHON_PREFERENCE = "only-managed"; $env:VIRTUAL_ENV = $null
    $sync = @("sync", "--frozen", "--no-dev", "--python", "cpython-3.13-windows-x86_64", "--project", $App)
    & $exe @sync --extra voice
    if ($LASTEXITCODE -ne 0) {
        Say "The voice parts did not install. Trying without them."
        & $exe @sync
        if ($LASTEXITCODE -ne 0) { throw "Installing did not finish. Check the internet connection and the free disk space, then run this again." }
    }
    if (Test-Path "$Root\cache") { Remove-Item "$Root\cache" -Recurse -Force -ErrorAction SilentlyContinue }

    Step "4 of 4  Making the icon"
    $shell = New-Object -ComObject WScript.Shell
    foreach ($l in $Links) {
        $s = $shell.CreateShortcut($l); $s.TargetPath = $PyW; $s.Arguments = "-m kitchen.desktop"; $s.WorkingDirectory = $App
        $s.IconLocation = "$App\kitchen\static\icon.ico"; $s.Description = "Your notes, plans and assistant"; $s.Save()
    }
    New-Item $Listed -Force | Out-Null
    @{ DisplayName = "Kitchen Table"; Publisher = "Kitchen Table OS"; DisplayIcon = "$App\kitchen\static\icon.ico"; InstallLocation = $Root; UninstallString = "cmd /c `"`"$App\setup.cmd`" uninstall`"" }.GetEnumerator() |
        ForEach-Object { New-ItemProperty $Listed -Name $_.Key -Value $_.Value -Force | Out-Null }
    New-ItemProperty $Listed -Name NoModify -Value 1 -PropertyType DWord -Force | Out-Null

    Write-Host ""
    Say "Done. Kitchen Table opens in your browser now. Next time, use its icon on the desktop."
    Tell @("open")
    if ($LASTEXITCODE -ne 0) { throw "It was installed but did not start. The file $Root\data\log.txt says why." }
}
function Uninstall {
    Write-Host ""
    Say "This removes Kitchen Table, its settings and saved keys. Your notes folder stays where it is."
    if ((Read-Host "  Remove it? [y/N]") -notmatch "^[Yy]") { Say "Nothing was changed."; return }
    Tell @("stop"); Tell @("autostart", "off")
    foreach ($l in $Links) { if (Test-Path $l) { Remove-Item $l -Force } }
    Set-Location $env:TEMP
    # this file itself is in the app folder, so that goes last: if something fails, removing it can be tried again
    foreach ($n in Get-ChildItem $Root -Force) { if ($n.Name -ne "app") { Remove-Folder $n.FullName } }
    Remove-Folder $Root
    if (Test-Path $Listed) { Remove-Item $Listed -Recurse -Force }
    Say "Removed."
}
try { if ($env:KT_WHAT -eq "uninstall") { Uninstall } else { Install } }
catch { Write-Host ""; Write-Host "  $($_.Exception.Message)" -ForegroundColor Yellow; Write-Host ""; exit 1 }
