# Check the state of the logs on a windows host, does not modify anything.
param(
    [bool]$Sysmon,
    [string]$SysmonConfig,
    [bool]$Audit,
    [object[]]$AuditPolicy,
    [int]$ModuleLogging,
    [int]$ScriptBlockLogging,
    [bool]$AppLocker,
    [string[]]$AppLockerEventLogs
)
$ErrorActionPreference = 'Continue'
$Ansible.Changed = $false

function Write-Check([string]$Name, [bool]$Ok, [string]$Detail) {
    @{ name = $Name; ok = $Ok; detail = $Detail.Trim() }
}

if ($Sysmon) {
    $service = Get-Service -Name Sysmon64 -ErrorAction SilentlyContinue
    if ($service.Status -eq 'Running') {
        $output = (& C:\Windows\Sysmon64.exe -accepteula -c 2>&1 | Out-String)
        $version = [regex]::Match($output, 'System Monitor v\S+').Value
        $hash = [regex]::Match($output, 'Config hash:\s+SHA256=(\S+)').Groups[1].Value
        $wanted = (Get-FileHash -LiteralPath $SysmonConfig -Algorithm SHA256 -ErrorAction SilentlyContinue).Hash
        $ok = $hash -and $hash -eq $wanted
        $detail = "$version, config $($hash.PadRight(12).Substring(0, 12))"
        if (-not $ok) { $detail += ', not the configuration of this extension' }
        Write-Check 'sysmon' $ok $detail
    } else {
        Write-Check 'sysmon' $false "service : $(if ($service) { $service.Status } else { 'not installed' })"
    }
}

if ($Audit) {
    $effective = @{}
    auditpol.exe /get /category:* /r | Where-Object { $_ } | ConvertFrom-Csv | ForEach-Object { $effective[$_.Subcategory] = $_.'Inclusion Setting' }
    $missing = foreach ($policy in $AuditPolicy) {
        foreach ($type in $policy.audit_type) {
            if ("$($effective[$policy.subcategory])" -notmatch $type) { "$($policy.subcategory) ($type)" }
        }
    }
    $detail = if ($missing) { "missing : $($missing -join ', '), a GPO can replace the policy" } else { "$(@($AuditPolicy).Count) subcategories" }
    Write-Check 'audit policy' (-not $missing) $detail

    $commandLine = (Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System\Audit' -ErrorAction SilentlyContinue).ProcessCreationIncludeCmdLine_Enabled
    Write-Check 'command line in 4688' ($commandLine -eq 1) ''

    $powershell = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell'
    $module = [int](Get-ItemProperty -Path "$powershell\ModuleLogging" -ErrorAction SilentlyContinue).EnableModuleLogging
    $block = [int](Get-ItemProperty -Path "$powershell\ScriptBlockLogging" -ErrorAction SilentlyContinue).EnableScriptBlockLogging
    Write-Check 'powershell logs' ($module -eq $ModuleLogging -and $block -eq $ScriptBlockLogging) "4103 : $module, 4104 : $block"
}

if ($AppLocker) {
    $disabled = @($AppLockerEventLogs | Where-Object { -not (Get-WinEvent -ListLog $_ -ErrorAction SilentlyContinue).IsEnabled })
    $service = (Get-Service -Name AppIDSvc -ErrorAction SilentlyContinue).Status
    $modes = @{}
    ([xml](Get-AppLockerPolicy -Effective -Xml)).AppLockerPolicy.RuleCollection | Where-Object { $_ } | ForEach-Object { $modes[$_.Type] = $_.EnforcementMode }
    # Enabled : the policy was already there and blocks programs, the extension did not replace it
    $missing = @('Exe', 'Msi', 'Script', 'Appx' | Where-Object { $modes[$_] -notin 'AuditOnly', 'Enabled' })
    $enforced = @($modes.Keys | Where-Object { $modes[$_] -eq 'Enabled' })
    $problems = @()
    if ($service -ne 'Running') { $problems += "service AppIDSvc : $service" }
    if ($disabled) { $problems += "event logs disabled : $($disabled -join ', ')" }
    if ($missing -and -not $enforced) { $problems += "no rule for : $($missing -join ', ')" }
    $detail = if ($problems) { $problems -join ', ' } elseif ($enforced) { "policy not replaced, it blocks : $($enforced -join ', ')" } else { 'audit only' }
    Write-Check 'applocker' (-not $problems) $detail
}
