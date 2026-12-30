# Check the state of the agents on a windows host, does not modify anything.
param(
    [string]$WinlogbeatHome,
    [string]$WinlogbeatVersion,
    [string]$SysmonConfigHash,
    [string[]]$EventLogs,
    [object[]]$AuditPolicy
)
$ErrorActionPreference = 'Continue'
$Ansible.Changed = $false

function Write-Check([string]$Name, [bool]$Ok, [string]$Detail, [string]$Fix) {
    @{ name = $Name; ok = $Ok; detail = $Detail.Trim(); fix = $Fix }
}

$provision = 'launch provision_extension elk'

# Winlogbeat
$exe = "$WinlogbeatHome\winlogbeat.exe"
if (Test-Path -LiteralPath $exe) {
    $version = (& $exe version | Out-String)
    Write-Check 'winlogbeat version' ($version -match "version $([regex]::Escape($WinlogbeatVersion)) ") $version $provision

    $config = (& $exe test config -c winlogbeat.yml 2>&1 | Out-String)
    Write-Check 'winlogbeat configuration' ($LASTEXITCODE -eq 0) $config 'check winlogbeat_event_logs'

    $output = (& $exe test output -c winlogbeat.yml 2>&1 | Out-String)
    $ok = $LASTEXITCODE -eq 0
    # without the json answer of elasticsearch
    $errors = ($output -split "`n" | Where-Object { $_ -match 'ERROR' }) -join ' ' -replace '\{.*'
    Write-Check 'winlogbeat connection to elasticsearch' $ok $errors 'check that the elk vm is started, a 401 or certificate error is fixed by provision_extension elk'
} else {
    Write-Check 'winlogbeat version' $false "$exe not found" $provision
}
$service = Get-Service -Name winlogbeat -ErrorAction SilentlyContinue
Write-Check 'winlogbeat service' ($service.Status -eq 'Running') "status : $($service.Status)" 'Start-Service winlogbeat, the logs are in C:\Program Files\Winlogbeat-Data\Winlogbeat\logs'

# Sysmon
$service = Get-Service -Name Sysmon64 -ErrorAction SilentlyContinue
Write-Check 'sysmon service' ($service.Status -eq 'Running') "status : $($service.Status)" $provision
if ($service) {
    $sysmon = (& C:\Windows\Sysmon64.exe -accepteula -c 2>&1 | Out-String)
    $version = [regex]::Match($sysmon, 'System Monitor v\S+').Value
    $hash = [regex]::Match($sysmon, 'Config hash:\s+(\S+)').Groups[1].Value
    Write-Check 'sysmon configuration' ($hash -eq "SHA256=$SysmonConfigHash") "$version, config $hash" 'another tool changed the sysmon configuration, launch provision_extension elk'
}

# Event logs
foreach ($name in $EventLogs) {
    $log = Get-WinEvent -ListLog $name -ErrorAction SilentlyContinue
    Write-Check "event log $name" ([bool]$log.IsEnabled) "enabled : $($log.IsEnabled)" "wevtutil sl `"$name`" /e:true"
}

# Audit policy, the effective one
$effective = @{}
auditpol.exe /get /category:* /r | Where-Object { $_ } | ConvertFrom-Csv | ForEach-Object { $effective[$_.Subcategory] = $_.'Inclusion Setting' }
$missing = foreach ($policy in $AuditPolicy) {
    foreach ($type in $policy.audit_type) {
        if ("$($effective[$policy.subcategory])" -notmatch $type) { "$($policy.subcategory) ($type)" }
    }
}
Write-Check 'audit policy' (-not $missing) "missing : $($missing -join ', ')" 'a GPO can replace the policy, see gpresult /h, then launch provision_extension elk'

$powershell = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell'
$module = (Get-ItemProperty -Path "$powershell\ModuleLogging" -ErrorAction SilentlyContinue).EnableModuleLogging
$block = (Get-ItemProperty -Path "$powershell\ScriptBlockLogging" -ErrorAction SilentlyContinue).EnableScriptBlockLogging
Write-Check 'powershell logs' ($module -eq 1 -and $block -eq 1) "module logging : $module, script block logging : $block" $provision
