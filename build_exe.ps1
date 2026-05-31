$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = Join-Path $projectRoot "venv\\Scripts\\python.exe"
$specFile = Join-Path $projectRoot "ChemistrY.spec"
$distExe = Join-Path $projectRoot "dist\\ChemistrY.exe"
$installerScript = Join-Path $projectRoot "installer\\ChemistrY.iss"
$versionFile = Join-Path $projectRoot "desktop\\update_client.py"
$releaseDir = Join-Path $projectRoot "release"

function Get-AppVersion {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path
    )

    $content = Get-Content -Path $Path -Raw
    $match = [regex]::Match($content, 'DEFAULT_APP_VERSION\s*=\s*"([^"]+)"')
    if (-not $match.Success) {
        throw "Could not determine DEFAULT_APP_VERSION from '$Path'."
    }

    return $match.Groups[1].Value
}

function Find-InnoSetupCompiler {
    $candidates = New-Object System.Collections.Generic.List[string]

    $isccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($isccCommand) {
        $candidates.Add($isccCommand.Source)
    }

    if ($env:ProgramFiles) {
        $programFilesPath = Join-Path $env:ProgramFiles "Inno Setup 6\\ISCC.exe"
        if (Test-Path $programFilesPath) {
            $candidates.Add($programFilesPath)
        }
    }

    if (${env:ProgramFiles(x86)}) {
        $programFilesX86Path = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\\ISCC.exe"
        if (Test-Path $programFilesX86Path) {
            $candidates.Add($programFilesX86Path)
        }
    }

    return $candidates | Select-Object -Unique | Select-Object -First 1
}

if (-not (Test-Path $pythonExe)) {
    throw "Virtual environment Python was not found at '$pythonExe'."
}

if (-not (Test-Path $specFile)) {
    throw "Spec file was not found at '$specFile'."
}

& $pythonExe -m pip show pyinstaller | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "PyInstaller is not installed in this virtual environment."
    Write-Host "Install it with:"
    Write-Host "  venv\\Scripts\\python.exe -m pip install pyinstaller"
    exit 1
}

& $pythonExe -m PyInstaller --clean --noconfirm $specFile
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

if (-not (Test-Path $distExe)) {
    throw "Built executable was not found at '$distExe'."
}

if (-not (Test-Path $installerScript)) {
    throw "Installer script was not found at '$installerScript'."
}

New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null

$appVersion = Get-AppVersion -Path $versionFile
$appVersionSafe = $appVersion -replace '[^0-9A-Za-z._-]', '_'
$innoCompiler = Find-InnoSetupCompiler

Write-Host ""
Write-Host "Build complete."
Write-Host "EXE: dist\\ChemistrY.exe"

if (-not $innoCompiler) {
    Write-Warning "Inno Setup 6 was not found. The installer script is ready at 'installer\\ChemistrY.iss'."
    Write-Host "Install Inno Setup and rerun this script to generate the shortcut-enabled installer."
    exit 0
}

& $innoCompiler "/Qp" "/DAppVersion=$appVersion" "/DAppVersionSafe=$appVersionSafe" "/DSourceExe=$distExe" $installerScript
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "Installer: release\\ChemistrY_Setup_$appVersionSafe.exe"

