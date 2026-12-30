# Create one harmless event with the marker in each collected event log.
param([string]$Marker)
$ErrorActionPreference = 'Continue'
$Ansible.Changed = $false

# sysmon 1, security 4688, windows powershell 400, powershell operational 4104
& powershell.exe -NoProfile -NonInteractive -Command "Write-Output $Marker" | Out-Null

# system 7045, the service is disabled and removed immediately
New-Service -Name $Marker -BinaryPathName 'C:\Windows\System32\cmd.exe' -StartupType Disabled | Out-Null
& sc.exe delete $Marker | Out-Null

# wmi 5858, the class does not exist
Get-WmiObject -Query "select * from $Marker" -ErrorAction SilentlyContinue | Out-Null

# application 100
& eventcreate.exe /L APPLICATION /T INFORMATION /ID 100 /SO GOAD /D $Marker | Out-Null
