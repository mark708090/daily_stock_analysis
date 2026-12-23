$ErrorActionPreference = 'Stop'

Write-Host 'Building React UI (static assets)...'
Push-Location 'apps\dsa-web'
npm ci
if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
npm run build
if ($LASTEXITCODE -ne 0) { throw 'Web build failed.' }
Pop-Location

Write-Host 'Starting Electron desktop (dev mode)...'
Push-Location 'apps\dsa-desktop'
npm ci
if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
npm run dev
Pop-Location
