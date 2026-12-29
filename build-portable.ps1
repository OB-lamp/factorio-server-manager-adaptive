$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $distributionRoot = Join-Path $PSScriptRoot 'dist'
    $buildRoot = Join-Path $PSScriptRoot 'build'
    $version = & python -c 'from factorio_server_manager.edition import ADAPTIVE_FACTORIO_VERSIONS; print(ADAPTIVE_FACTORIO_VERSIONS[-1])'
    if ($LASTEXITCODE -ne 0) { throw 'Cannot read supported Factorio version.' }
    $managerVersion = & python -c 'from factorio_server_manager.edition import MANAGER_VERSION; print(MANAGER_VERSION)'
    if ($LASTEXITCODE -ne 0) { throw 'Cannot read manager version.' }
    & python -m PyInstaller --noconfirm --clean --onedir --windowed --name FactorioServerManager --distpath $distributionRoot --workpath (Join-Path $buildRoot 'pyinstaller') --specpath $buildRoot package_launcher.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
    $applicationRoot = Join-Path $distributionRoot 'FactorioServerManager'
    Copy-Item -LiteralPath 'README.md', 'PACKAGE-README.txt' -Destination $applicationRoot
    $archivePath = Join-Path $distributionRoot "Factorio-Server-Manager-$version-Adaptive-v$managerVersion-Windows-x64.zip"
    Compress-Archive -Path (Join-Path $applicationRoot '*') -DestinationPath $archivePath -Force
    $hash = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    $hashPath = "$archivePath.sha256"
    "$hash  $([System.IO.Path]::GetFileName($archivePath))" | Set-Content -LiteralPath $hashPath -Encoding ascii
    Write-Output $archivePath
    Write-Output $hashPath
} finally {
    Pop-Location
}
