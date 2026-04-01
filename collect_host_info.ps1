<#
.SYNOPSIS
    Collects host system information and writes it as JSON for the agent container.
.DESCRIPTION
    Run this script BEFORE 'docker compose up' so the agent can report
    the real host system info instead of container-level info.
    Output: ./agent/host_info.json
#>

$ErrorActionPreference = "Stop"

# ── OS Information ──
$os = Get-CimInstance Win32_OperatingSystem
$osInfo = @{
    name      = $os.Caption.Trim()
    version   = $os.Version
    build     = $os.BuildNumber
    arch      = $env:PROCESSOR_ARCHITECTURE
}

# ── CPU Information ──
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cpuInfo = @{
    name   = $cpu.Name.Trim()
    cores  = (Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum
    logical_processors = $env:NUMBER_OF_PROCESSORS
    arch   = $cpu.Architecture   # 9 = x64, 5 = ARM64, 0 = x86
}

# ── Memory Information ──
$memInfo = @{
    total_mb     = [math]::Round($os.TotalVisibleMemorySize / 1024)
    available_mb = [math]::Round($os.FreePhysicalMemory / 1024)
}

# ── Disk Information ──
$projectDrive = (Get-Item $PSScriptRoot).PSDrive.Name + ":"
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$projectDrive'"
$diskInfo = @{
    drive     = $projectDrive
    total_gb  = [math]::Round($disk.Size / 1GB, 1)
    free_gb   = [math]::Round($disk.FreeSpace / 1GB, 1)
    used_gb   = [math]::Round(($disk.Size - $disk.FreeSpace) / 1GB, 1)
}

# ── Installed Runtimes ──
function Get-RuntimeVersion($cmd) {
    try {
        $output = & cmd /c "$cmd 2>&1" | Select-Object -First 1
        return $output.Trim()
    } catch {
        return $null
    }
}

$runtimes = @{
    Python  = Get-RuntimeVersion "python --version"
    NodeJS  = Get-RuntimeVersion "node --version"
    Java    = Get-RuntimeVersion "java -version"
    Go      = Get-RuntimeVersion "go version"
    Docker  = Get-RuntimeVersion "docker --version"
}

# ── Build JSON ──
$hostInfo = @{
    hostname  = $env:COMPUTERNAME
    os        = $osInfo
    cpu       = $cpuInfo
    memory    = $memInfo
    disk      = $diskInfo
    runtimes  = $runtimes
    collected_at = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
}

$outputPath = Join-Path $PSScriptRoot "agent" "host_info.json"
$hostInfo | ConvertTo-Json -Depth 4 | Out-File -FilePath $outputPath -Encoding UTF8

Write-Host "✅ Host info collected → $outputPath" -ForegroundColor Green
