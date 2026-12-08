#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
function Get-CimInstance($ClassName, $Property, $Namespace) {
    switch ($ClassName) {
        Win32_Battery { [pscustomobject]@{BatteryStatus=2;EstimatedChargeRemaining=0;PowerManagementSupported=$false;DeviceID='PRIVATE-BATTERY'} }
        Win32_VideoController {
            [pscustomobject]@{Name='GPU <fixture>'; PNPDeviceID='PCI\VEN_10DE&DEV_1234\PRIVATE-INSTANCE'; DriverVersion='1.0'; SerialNumber='PRIVATE-SERIAL'}
        }
        Win32_PnPSignedDriver {
            [pscustomobject]@{DeviceClass='Bluetooth';DeviceID='BTHENUM\PRIVATE-PEER';DeviceName='PRIVATE-NAME'}
        }
        Win32_EncryptableVolume { throw 'PRIVATE-ERROR' }
    }
}
function Get-ItemProperty($LiteralPath, $Name) {
    if ($LiteralPath -ne 'HKLM:\HARDWARE\DESCRIPTION\System\BIOS') { throw 'Unexpected path' }
    [pscustomobject]@{SystemProductName='Fixture A16';BIOSVersion='F02';PSPath=$LiteralPath;SerialNumber='PRIVATE-ID'}
}
function Get-ItemPropertyValue($LiteralPath,$Name,$ErrorAction) { 'Fixture vendor' }
function Get-Disk { [pscustomobject]@{Number=0;Model='Test disk';Size=1024;SerialNumber='PRIVATE-DISK'} }
function Get-Partition { @() }
function Get-PhysicalDisk {
    foreach ($model in 'Fixture A','Fixture B') { [pscustomobject]@{Model=$model; HealthStatus='Healthy'} }
}
function Get-StorageReliabilityCounter($PhysicalDisk) {
    if ($PhysicalDisk.Model -eq 'Fixture A') { throw 'PRIVATE-COUNTER-ERROR' }
    [pscustomobject]@{Wear=0;Temperature=31;ReadErrorsUncorrected=2;SerialNumber='PRIVATE-DISK'}
}
function powercfg.exe {
    $global:LASTEXITCODE = 0
    'Available:', '    Hibernate', 'Unavailable:', '    Standby (S3)', '        PRIVATE-REASON'
}
function Get-Tpm { [pscustomobject]@{TpmPresent=$true; TpmReady=$false;OwnerAuth='PRIVATE-KEY'} }
function Confirm-SecureBootUEFI { $false }
$root = Join-Path ([IO.Path]::GetTempPath()) ('fron-test-' + [guid]::NewGuid().ToString('N'))
$script = Join-Path $PSScriptRoot '../migration/windows/Export-FronHardware.ps1'
try {
    $null = & $script -OutputDirectory $root
    $json = [IO.File]::ReadAllText((Join-Path $root 'hardware-report.json'))
    $page = [IO.File]::ReadAllText((Join-Path $root 'hardware-report.html'))
    $s = ($json | ConvertFrom-Json).sections
    if ($s.platform.items[0].Model -ne 'Fixture A16' -or $null -ne $s.platform.items[0].TotalPhysicalMemory -or $s.platform.items[0].source -ne 'registry') { throw 'Wrong platform fallback' }
    if ($s.bios.items[0].SMBIOSBIOSVersion -ne 'F02' -or $s.bios.items[0].Manufacturer -ne 'Fixture vendor') { throw 'Wrong BIOS fallback' }
    if ($s.batteries.status -ne 'ok' -or $s.batteries.items[0].EstimatedChargeRemaining -ne 0) { throw 'Wrong battery inventory' }
    if ($s.batteries.items[0].PowerManagementSupported -isnot [bool] -or $s.batteries.items[0].PowerManagementSupported) { throw 'Lost power capability' }
    if ($s.cpu_features.status -eq 'ok') {
        $avx2 = @($s.cpu_features.items | Where-Object feature -eq 'AVX2')
        if ($avx2.Count -ne 1 -or $avx2[0].available -ne [FronAudit.Processor]::IsProcessorFeaturePresent(40)) { throw 'Wrong AVX2 result' }
    }
    if ($s.sleep.items.Count -ne 2 -or $s.sleep.items[1].group -ne 'Unavailable:' -or $s.sleep.items[0].state -ne 'Hibernate') { throw 'Wrong sleep groups' }
    $drives = $s.disk_reliability.items
    if ($drives.Count -ne 2 -or $drives[0].counters -ne 'unavailable' -or $drives[1].counters -ne 'ok' -or $drives[1].Wear -ne 0 -or $drives[1].ReadErrorsUncorrected -ne 2) { throw 'Wrong reliability counters' }
    if (($json + $page) -match 'PRIVATE-' -or $page -match '<fixture>') { throw 'Unexpected disclosure' }
    if ($page -notmatch '&lt;fixture&gt;' -or $s.graphics.items[0].pci_model -ne '10de:1234') { throw 'Wrong model rendering' }
    if ($s.bitlocker.status -ne 'unavailable' -or $s.partitions.status -ne 'ok' -or $s.partitions.items.Count) { throw 'Wrong status' }
    if ($s.secure_boot.items[0].enabled -ne $false -or $s.secure_boot.status -ne 'ok') { throw 'Lost explicit false' }
    $conflict = $false
    try { $null = & $script -OutputDirectory $root } catch { $conflict = $true }
    if (-not $conflict -or [IO.File]::ReadAllText((Join-Path $root 'hardware-report.json')) -ne $json) { throw 'Existing report overwritten' }
    'OK: model IDs, provider status, data minimization, HTML escaping, overwrite protection'
} finally {
    if ([IO.Directory]::Exists($root)) {
        foreach ($file in @('hardware-report.json','hardware-report.html')) {
            [IO.File]::Delete((Join-Path $root $file))
        }
        [IO.Directory]::Delete($root)
    }
}
