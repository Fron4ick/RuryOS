#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$OutputDirectory = (Join-Path (Get-Location) ('fron-audit-' + (Get-Date -Format 'yyyyMMdd-HHmmss')))
)

$ErrorActionPreference = 'Stop'
$sections = [ordered]@{}

function Read-Section([string]$Name, [scriptblock]$Probe) {
    try {
        $items = @(& $Probe)
        $sections[$Name] = [ordered]@{ status = 'ok'; items = $items }
    } catch {
        # Provider errors can contain machine names, user paths or device IDs.
        $sections[$Name] = [ordered]@{ status = 'unavailable'; items = @() }
    }
}

function Get-PciModel([string]$DeviceId) {
    if ($DeviceId -match '^PCI\\VEN_([0-9A-F]{4})&DEV_([0-9A-F]{4})') {
        return ($Matches[1] + ':' + $Matches[2]).ToLowerInvariant()
    }
    return $null
}

# Write both formats into a private working directory first. Publishing a new
# directory prevents a failed or concurrent run from mixing two inventories.
$target = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
if (Test-Path -LiteralPath $target) { throw 'OutputDirectory already exists. Choose a new directory.' }
$parent = [IO.Path]::GetDirectoryName($target)
if (-not [IO.Directory]::Exists($parent)) { throw 'Parent directory does not exist.' }

Read-Section 'platform' {
    try {
        $system = Get-CimInstance Win32_ComputerSystem -Property Manufacturer,Model,TotalPhysicalMemory
        if (-not $system) { throw 'No computer system' }
        $system | Select-Object Manufacturer,Model,TotalPhysicalMemory
    } catch {
        $info = Get-ItemProperty -LiteralPath 'HKLM:\HARDWARE\DESCRIPTION\System\BIOS' -Name SystemProductName
        if ([string]::IsNullOrWhiteSpace($info.SystemProductName)) { throw 'No system model' }
        [pscustomobject]@{
            Model = $info.SystemProductName
            Manufacturer = Get-ItemPropertyValue -LiteralPath $info.PSPath -Name SystemManufacturer -ErrorAction SilentlyContinue
            TotalPhysicalMemory = $null
            source = 'registry'
        }
    }
}
Read-Section 'board' {
    Get-CimInstance Win32_BaseBoard -Property Manufacturer,Product,Version |
        Select-Object Manufacturer,Product,Version
}
Read-Section 'bios' {
    try {
        $bios = Get-CimInstance Win32_BIOS -Property Manufacturer,SMBIOSBIOSVersion
        if (-not $bios) { throw 'No BIOS' }
        $bios | Select-Object Manufacturer,SMBIOSBIOSVersion
    } catch {
        $info = Get-ItemProperty -LiteralPath 'HKLM:\HARDWARE\DESCRIPTION\System\BIOS' -Name BIOSVersion
        if ([string]::IsNullOrWhiteSpace($info.BIOSVersion)) { throw 'No BIOS version' }
        [pscustomobject]@{
            SMBIOSBIOSVersion = $info.BIOSVersion
            Manufacturer = Get-ItemPropertyValue -LiteralPath $info.PSPath -Name BIOSVendor -ErrorAction SilentlyContinue
            source = 'registry'
        }
    }
}
Read-Section 'windows' {
    Get-CimInstance Win32_OperatingSystem -Property Caption,Version,BuildNumber,OSArchitecture |
        Select-Object Caption,Version,BuildNumber,OSArchitecture
}
Read-Section 'cpu' {
    Get-CimInstance Win32_Processor -Property Name,NumberOfCores,NumberOfLogicalProcessors |
        Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
}
Read-Section 'cpu_features' {
    if (-not ('FronAudit.Processor' -as [type])) {
        Add-Type -Namespace FronAudit -Name Processor -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32.dll")]
public static extern bool IsProcessorFeaturePresent(uint feature);
'@
    }
    $features = [ordered]@{ SSE=6; SSE2=10; SSE3=13; SSSE3=36; SSE41=37; SSE42=38; AVX=39; AVX2=40; AVX512F=41 }
    foreach ($entry in $features.GetEnumerator()) {
        [pscustomobject]@{ feature=$entry.Key; available=[FronAudit.Processor]::IsProcessorFeaturePresent($entry.Value) }
    }
}
Read-Section 'batteries' {
    $fields = @('BatteryStatus','EstimatedChargeRemaining','DesignCapacity','FullChargeCapacity','DesignVoltage',
                'PowerManagementSupported','PowerManagementCapabilities')
    Get-CimInstance Win32_Battery -Property $fields | Select-Object -Property $fields
}
Read-Section 'graphics' {
    foreach ($gpu in Get-CimInstance Win32_VideoController) {
        [pscustomobject]@{
            model = $gpu.Name
            pci_model = Get-PciModel $gpu.PNPDeviceID
            driver_version = $gpu.DriverVersion
            current_width = $gpu.CurrentHorizontalResolution
            current_height = $gpu.CurrentVerticalResolution
            current_hz = $gpu.CurrentRefreshRate
        }
    }
}
Read-Section 'controllers' {
    $classes = @('NET','MEDIA','Bluetooth','SCSIAdapter','HDC','System')
    foreach ($device in Get-CimInstance Win32_PnPSignedDriver) {
        # Bluetooth peers and virtual adapters can have personal display names.
        # Only export bus model fields of locally attached PCI/USB controllers.
        if ($device.DeviceClass -notin $classes) { continue }
        $pci = Get-PciModel $device.DeviceID
        $usb = $null
        if ($device.DeviceID -match '^USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})') {
            $usb = ($Matches[1] + ':' + $Matches[2]).ToLowerInvariant()
        }
        if ($pci -or $usb) {
            [pscustomobject]@{ class = $device.DeviceClass; model = $device.DeviceName
                pci_model = $pci; usb_model = $usb; driver_version = $device.DriverVersion }
        }
    }
}
Read-Section 'disks' {
    Get-Disk | Select-Object Number,Model,BusType,PartitionStyle,Size,IsBoot,IsSystem,
        @{Name='Health';Expression={[string]$_.HealthStatus}}
}
Read-Section 'partitions' {
    Get-Partition | Select-Object DiskNumber,PartitionNumber,Type,Offset,Size,IsBoot,IsSystem
}
Read-Section 'disk_reliability' {
    foreach ($drive in Get-PhysicalDisk) {
        $row = [ordered]@{ model = $drive.Model; health = [string]$drive.HealthStatus; counters = 'unavailable' }
        try {
            $stats = Get-StorageReliabilityCounter -PhysicalDisk $drive -ErrorAction Stop
            foreach ($key in @('Temperature','Wear','PowerOnHours','ReadErrorsUncorrected','WriteErrorsUncorrected')) {
                if ($null -ne $stats.$key) {
                    $row[$key] = $stats.$key
                    $row.counters = 'ok'
                }
            }
        } catch { } # Keep this drive and continue with other physical disks.
        [pscustomobject]$row
    }
}
Read-Section 'sleep' {
    $lines = @(powercfg.exe /a)
    if ($LASTEXITCODE -ne 0) { throw 'Power capabilities unavailable' }
    $group = $null
    $states = @(foreach ($line in $lines) {
        if ($line -match '^\S.*[:：]\s*$') { $group = $line.Trim() }
        elseif ($group -and $line -match '^ {4}(\S.*)$') {
            [pscustomobject]@{ group = $group; state = $Matches[1].Trim() }
        }
    })
    if (-not $states.Count) { throw 'Unrecognized power capabilities output' }
    $states
}
Read-Section 'bitlocker' {
    # Query only the protection state and drive letter, never key protectors.
    Get-CimInstance -Namespace 'root/CIMV2/Security/MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume -Property DriveLetter,ProtectionStatus |
        Select-Object DriveLetter,ProtectionStatus
}
Read-Section 'secure_boot' {
    [pscustomobject]@{ enabled = Confirm-SecureBootUEFI }
}
Read-Section 'tpm' {
    Get-Tpm | Select-Object TpmPresent,TpmReady
}

$report = [ordered]@{ schema_version = 1; platform = 'windows'
    collected_utc = [datetime]::UtcNow.ToString('o'); sections = $sections }
$utf8 = New-Object Text.UTF8Encoding($false)
$staging = Join-Path $parent ('.fron-audit-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($staging)
try {
    [IO.File]::WriteAllText((Join-Path $staging 'hardware-report.json'), ($report | ConvertTo-Json -Depth 6), $utf8)
    $body = foreach ($name in $sections.Keys) {
        $section = $sections[$name]
        '<section><h2>' + $name + '</h2>'
        if ($section.status -eq 'unavailable') {
            '<p>Unavailable (provider missing or access limited).</p>'
        } elseif ($section.items.Count -eq 0) {
            '<p>No matching entries returned.</p>'
        } else {
            foreach ($item in $section.items) {
                '<dl>'
                foreach ($prop in $item.PSObject.Properties) {
                    '<dt>' + [Net.WebUtility]::HtmlEncode($prop.Name) + '</dt><dd>' +
                        [Net.WebUtility]::HtmlEncode([string]$prop.Value) + '</dd>'
                }
                '</dl>'
            }
        }
        '</section>'
    }
    $page = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Fron hardware report</title><style>body{font:1rem/1.5 system-ui;max-width:64rem;margin:auto;padding:1rem}dl{display:grid;grid-template-columns: minmax(9rem,1fr) 2fr;border-top:1px solid #999;padding:.5rem}dd{overflow-wrap:anywhere}</style><h1>Windows hardware report</h1><p>' + $report.collected_utc + '</p>' + ($body -join [Environment]::NewLine) + '</html>'
    [IO.File]::WriteAllText((Join-Path $staging 'hardware-report.html'), $page, $utf8)
    [IO.Directory]::Move($staging, $target)
} finally {
    # Only the two files created by this invocation can be cleaned up.
    if ([IO.Directory]::Exists($staging)) {
        foreach ($file in @('hardware-report.json','hardware-report.html')) {
            [IO.File]::Delete((Join-Path $staging $file))
        }
        [IO.Directory]::Delete($staging)
    }
}
Write-Output $target
