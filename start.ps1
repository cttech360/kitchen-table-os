# Kitchen Table for Windows. Run it through start.cmd, which also works by double-clicking.
# Written for the PowerShell that comes with Windows (5.1), in plain ASCII.
param([string]$What = "start")
Set-Location $PSScriptRoot
$Link = "https://docs.docker.com/desktop/setup/install/windows-install/"

function Say($t) { Write-Host $t }
function Good($t) { Write-Host "  [ok] $t" -ForegroundColor Green }
function Stop-Here($t) { Write-Host ""; Write-Host $t -ForegroundColor Yellow; exit 1 }
function Yes($q) { $a = Read-Host "$q [Y/n]"; return ($a -eq "" -or $a -match "^[Yy]") }

function Find-Docker {
    if (Get-Command docker -ErrorAction SilentlyContinue) { return $true }
    # Just installed: this window does not know the new path yet
    foreach ($d in "$env:ProgramFiles\Docker\Docker\resources\bin", "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin") {
        if (Test-Path "$d\docker.exe") { $env:Path = "$d;$env:Path"; return $true }
    }
    return $false
}
function Engine {
    $kind = & docker info --format "{{.OSType}}" 2>$null
    if ($LASTEXITCODE -ne 0) { return "" }
    return "$kind".Trim()
}
function Get-Ready {
    if (-not (Find-Docker)) {
        Say "Kitchen Table runs in Docker, a free program (for personal use) that is not on this computer yet."
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Stop-Here "Install Docker Desktop from $Link, then run this again." }
        if (-not (Yes "Install Docker Desktop now?")) { Stop-Here "Fine. You can install it later from $Link, then run this again." }
        & winget install -e --id Docker.DockerDesktop
        if (-not (Find-Docker)) { Stop-Here "Docker did not install completely. Restart Windows, then run this again. If it still fails, install it from $Link." }
    }
    Good "Docker is installed"
    if (-not (Engine)) {
        $app = @("$env:ProgramFiles\Docker\Docker\Docker Desktop.exe", "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
        if ($app) { Start-Process $app }
        Say "  Docker is starting. The first time, a Docker window asks you to accept its terms. You can skip signing in."
        Write-Host "  Waiting" -NoNewline
        $until = (Get-Date).AddMinutes(5)
        while (-not (Engine) -and (Get-Date) -lt $until) { Write-Host "." -NoNewline; Start-Sleep 3 }
        Say ""
    }
    $kind = Engine
    if (-not $kind) {
        Stop-Here @"
Docker did not start. Look at the Docker Desktop window:
 - It asks for something (terms, a restart): do that, then run this again.
 - It mentions WSL: run  wsl --update  in a terminal, restart Windows, then run this again.
 - It mentions virtualization: that has to be switched on in the computer's BIOS settings.
"@
    }
    if ($kind -ne "linux") { Stop-Here "Docker is set to Windows containers. Right-click the Docker icon near the clock, choose 'Switch to Linux containers', then run this again." }
    & docker compose version *> $null
    if ($LASTEXITCODE -ne 0) { Stop-Here "This Docker is too old. Update Docker Desktop, then run this again." }
    Good "Docker is running"
}
function Setting($name, $default) {
    if (Test-Path .env) { foreach ($l in Get-Content .env -Encoding UTF8) { if ($l -match "^\s*$name\s*=\s*(.+?)\s*$") { return $Matches[1].Trim('"', "'") } } }
    return $default
}
function Ask-Folder {
    if (Test-Path .env) { return }
    $home1 = Join-Path $env:USERPROFILE "Vault"
    Say ""
    Say "Your notes are kept in an ordinary folder. Press Enter for $home1, or type another one."
    $f = (Read-Host "Folder").Trim().Trim('"')
    if (-not $f) { $f = $home1 }
    $f = [IO.Path]::GetFullPath([IO.Path]::Combine($env:USERPROFILE, $f))
    New-Item -ItemType Directory -Force -Path $f | Out-Null
    if (-not (Test-Path $f)) { Stop-Here "That folder could not be made. Run this again and choose another one." }
    # Without a byte order mark: Docker would not understand the first line otherwise
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot ".env"), "# More choices: .env.example`nVAULT_DIR='" + $f.Replace("\", "/").Replace("'", "\'") + "'`n")
    Good "Notes: $f"
}
function Open-When-Ready($port, $files) {
    Write-Host "  Almost there" -NoNewline
    for ($i = 0; $i -lt 60; $i++) {
        try {
            if ((Invoke-WebRequest "http://127.0.0.1:$port/healthz" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200) {
                Say ""; Good "Kitchen Table is open at http://localhost:$port"
                Start-Process "http://localhost:$port"; return
            }
        } catch { }
        Write-Host "." -NoNewline; Start-Sleep 1
    }
    Say ""; & docker compose -f $files logs --tail 20
    Stop-Here "It started but does not answer. The lines above say why; docs/troubleshooting.md may help."
}
function Up($files, $port) {
    Say ""
    Say "Building and starting. The first time this takes a few minutes."
    & docker compose -f $files up -d --build
    if ($LASTEXITCODE -ne 0) { Stop-Here "That did not work. If it says a port is taken, put  KT_PORT=7950  in the file .env and run this again. Otherwise look in docs/troubleshooting.md." }
    Open-When-Ready $port $files
}

switch ($What) {
    "start" { Get-Ready; Ask-Folder; Up "compose.yaml" (Setting "KT_PORT" "7940"); Say "  It keeps running, also after a restart once Docker Desktop is open. To stop it:  .\start.cmd stop" }
    "demo"  { Get-Ready; Up "compose.demo.yaml" "7941"; Say "  This is a made-up person's page. When you are done:  .\start.cmd stop" }
    "stop"  { Get-Ready; & docker compose -f compose.demo.yaml down; if (Test-Path .env) { & docker compose -f compose.yaml down }; Say "Stopped. Your notes and settings are kept." }
    "check" { Get-Ready; Say "Everything needed is here." }
    default { Say "  .\start.cmd         start Kitchen Table`n  .\start.cmd demo    look around with a made-up person's notes`n  .\start.cmd stop    stop both`n  .\start.cmd check   only check what is needed" }
}
