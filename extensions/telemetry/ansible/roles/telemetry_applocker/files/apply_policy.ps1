param([string]$Folder)
$Ansible.Changed = $false

function Get-EffectivePolicy {
    $xml = [string](Get-AppLockerPolicy -Effective -Xml)
    if ([string]::IsNullOrWhiteSpace($xml)) { throw 'The applocker policy can not be read' }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $hash = [System.BitConverter]::ToString($sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($xml))).Replace('-', '')
    @{ xml = [xml]$xml; hash = $hash }
}

$file = Join-Path $Folder 'applocker-audit.xml'
$saved = Join-Path $Folder 'applied.json'

# a policy in audit mode is replaced, but not a policy that really blocks something
$before = Get-EffectivePolicy
$enforced = @($before.xml.AppLockerPolicy.RuleCollection | Where-Object { $_ -and $_.EnforcementMode -eq 'Enabled' } | ForEach-Object { $_.Type })
if ($enforced) {
    @{ skipped = "$env:COMPUTERNAME already has an applocker policy that blocks programs ($($enforced -join ', ')), it is not replaced" }
    return
}

$fileHash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
if (Test-Path -LiteralPath $saved) {
    $last = Get-Content -LiteralPath $saved -Raw | ConvertFrom-Json
    if ($last.file -eq $fileHash -and $last.policy -eq $before.hash) {
        @{ skipped = '' }
        return
    }
}

Set-AppLockerPolicy -XmlPolicy $file
$after = Get-EffectivePolicy
@{ file = $fileHash; policy = $after.hash } | ConvertTo-Json | Set-Content -LiteralPath $saved -Encoding UTF8
$Ansible.Changed = $true
@{ skipped = '' }
