$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
New-Item -ItemType Directory -Force dist | Out-Null
if (!(Test-Path dist/engine/rsync.exe)) { throw 'Extract engine/ from the Windows release into dist/ first.' }
python make_icon.py
if ($LASTEXITCODE) {throw "icon failed"}
python -m PyInstaller --noconfirm --windowed --icon app.ico --name LightRsyncFiles --distpath build/package app.py
if ($LASTEXITCODE) {throw 'build failed'}
Copy-Item build/package/LightRsyncFiles/_internal dist -Recurse -Force
Copy-Item build/package/LightRsyncFiles/LightRsyncFiles.exe 'dist/轻链同步.exe' -Force
if (Test-Path -LiteralPath 'dist/LightRsyncFiles.exe') { Remove-Item -LiteralPath 'dist/LightRsyncFiles.exe' }

