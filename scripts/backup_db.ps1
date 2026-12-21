# TripFlow database backup: pg_dump + age encryption (NFR-29..NFR-33).
# age runs inside an alpine container (apk add age); pg_dump runs on the host.
# The age key is generated in the work dir and is NOT committed.
param(
  [string]$DatabaseUrl = "postgresql://postgres@localhost:5432/tripflow",
  [string]$WorkDir = "$env:TEMP\tripflow-backup"
)

$ErrorActionPreference = "Stop"
$pgDump = "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
$ageCmd = "apk add --no-cache age >/dev/null 2>&1;"

New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

Write-Output "1) Generate age key (if missing)"
docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd if [ ! -f /work/age.key ]; then age-keygen -o /work/age.key; fi" | Out-Null

Write-Output "2) Public recipient key"
$recipient = (docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age-keygen -y /work/age.key").Trim()
Write-Output "recipient=$recipient"

Write-Output "3) Dump database via pg_dump"
$dump = Join-Path $WorkDir "dump.sql"
& $pgDump $DatabaseUrl -f $dump

Write-Output "4) Encrypt dump with age"
docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age -r '$recipient' -o /work/dump.sql.age /work/dump.sql"

Write-Output "5) Decrypt and verify integrity"
docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age -d -i /work/age.key -o /work/dump.dec.sql /work/dump.sql.age; sha256sum /work/dump.sql /work/dump.dec.sql"

$plainBytes = (Get-Item $dump).Length
$encBytes = (Get-Item (Join-Path $WorkDir "dump.sql.age")).Length
$plainHash = (Get-FileHash $dump).Hash
$decHash = (Get-FileHash (Join-Path $WorkDir "dump.dec.sql")).Hash

Write-Output "plain_bytes=$plainBytes"
Write-Output "encrypted_bytes=$encBytes"
Write-Output "decrypt_matches_plain=$($decHash -eq $plainHash)"
