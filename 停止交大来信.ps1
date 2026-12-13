[CmdletBinding(SupportsShouldProcess=$true)]
param([ValidateSet(8787,8790)][int] $Port = 8787)

$ErrorActionPreference = 'Stop'
$listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $listener) {
    Write-Output "No local demo on port $Port."
    return
}
$serverId = $listener.OwningProcess
$process = Get-Process -Id $serverId
$server = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $serverId"
if ($server.Name -ne 'python.exe' -or $server.CommandLine -notmatch '(?:^|\s)demo\.py(?:\s|$)') {
    throw "Port $Port belongs to another program. No action taken."
}
$endpoint = "http://127.0.0.1:$Port/api/status"
$result = Invoke-RestMethod -Uri $endpoint -Method Post -Headers @{'X-Campus'='1'} -ContentType 'application/json' -Body '{}' -TimeoutSec 5
if (-not $result.PSObject.Properties['beat'] -or -not $result.PSObject.Properties['pending']) {
    throw "Unable to identify the campus demo on port $Port. No action taken."
}
if ($PSCmdlet.ShouldProcess("Campus demo on 127.0.0.1:$Port (PID $serverId)", 'Stop local service')) {
    Stop-Process -InputObject $process
    Write-Output "Stopped local demo on port $Port."
}
