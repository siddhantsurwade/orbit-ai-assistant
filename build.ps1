param([switch]$Stage)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv312\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Create .venv312 first. See README.md." }
New-Item -ItemType Directory -Path build -Force | Out-Null
& $python -c "import os; os.environ['QT_QPA_PLATFORM']='offscreen'; from PySide6.QtWidgets import QApplication; from orbit.widgets import icon; app=QApplication([]); assert icon().pixmap(192).save('build/orbit.ico')"
if ($LASTEXITCODE) { throw "Icon generation failed" }
$outputDir = if ($Stage) { "build/conversation" } else { "dist" }
$license = Join-Path $PSScriptRoot ".venv312\Lib\site-packages\sherpa_onnx-1.13.8.dist-info\licenses\LICENSE"
$options = @(
    "--noconfirm", "--onedir", "--windowed", "--noupx", "--name", "ORBIT",
    "--icon", "$PSScriptRoot\build\orbit.ico", "--specpath", "build",
    "--distpath", $outputDir, "--workpath", "build/cache",
    "--collect-all", "faster_whisper", "--collect-all", "ctranslate2",
    "--collect-binaries", "onnxruntime", "--collect-binaries", "sherpa_onnx",
    "--collect-all", "tzdata", "--collect-data", "certifi", "--collect-all", "espeakng_loader",
    "--add-data", "$PSScriptRoot\THIRD_PARTY.md:.", "--add-data", "$($license):licenses/sherpa-onnx",
    "--hidden-import", "sounddevice", "--hidden-import", "win32timezone", "--hidden-import", "win32cred",
    "--hidden-import", "win32com.client.dynamic", "--hidden-import", "google_auth_oauthlib.flow",
    "--hidden-import", "google.auth.transport.requests", "--hidden-import", "google.oauth2.credentials",
    "--exclude-module", "tkinter", "--exclude-module", "pytest", "main.py"
)
& $python -m PyInstaller @options
if ($LASTEXITCODE) { throw "Packaging failed" }
Write-Output "Built $outputDir\ORBIT\ORBIT.exe"
