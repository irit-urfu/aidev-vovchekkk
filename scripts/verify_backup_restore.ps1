param(
  [string]$SourceDatabaseUrl = "postgresql://postgres@localhost:5432/tripflow_e2e",
  [string]$RestoreAdminUrl = "postgresql://postgres@localhost:5432/postgres",
  [string]$RestoreDbName = "tripflow_restore_test",
  [string]$WorkDir = "$env:TEMP\tripflow-restore-verify"
)

$ErrorActionPreference = "Stop"
$pgDump = "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
$ageCmd = "apk add --no-cache age >/dev/null 2>&1;"

if (Test-Path $WorkDir) { Remove-Item -Recurse -Force $WorkDir }
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

$sw = [System.Diagnostics.Stopwatch]::StartNew()

docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age-keygen -o /work/age.key 2>/dev/null" | Out-Null
$recipient = (docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age-keygen -y /work/age.key").Trim()

$dump = Join-Path $WorkDir "backup.sql"
$enc = Join-Path $WorkDir "backup.sql.age"
$dec = Join-Path $WorkDir "restored.sql"

& $pgDump $SourceDatabaseUrl --no-owner --no-privileges -f $dump
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age -r '$recipient' -o /work/backup.sql.age /work/backup.sql"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$encBytes = (Get-Item $enc).Length
Write-Output "encrypted_bytes=$encBytes"
Write-Output "within_40mib=$($encBytes -le 41943040)"

docker run --rm -v "${WorkDir}:/work" alpine sh -c "$ageCmd age -d -i /work/age.key -o /work/restored.sql /work/backup.sql.age"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$restoreWatch = [System.Diagnostics.Stopwatch]::StartNew()
& $psql $RestoreAdminUrl -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $RestoreDbName;" | Out-Null
& $psql $RestoreAdminUrl -v ON_ERROR_STOP=1 -c "CREATE DATABASE $RestoreDbName;" | Out-Null

$restoreUrl = "postgresql://postgres@localhost:5432/$RestoreDbName"
& $psql $restoreUrl -v ON_ERROR_STOP=1 -q -f $dec | Out-Null
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$pyVerify = @"
import os, sys, urllib.request, subprocess, time, psycopg
src = psycopg.connect('$SourceDatabaseUrl')
dst = psycopg.connect('$restoreUrl')
src_tables = [r[0] for r in src.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").fetchall()]
dst_tables = [r[0] for r in dst.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").fetchall()]
assert src_tables == dst_tables and len(src_tables) > 0, f'{src_tables} != {dst_tables}'
for t in src_tables:
    c1 = src.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    c2 = dst.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
    assert c1 == c2, f'{t}: {c1} != {c2}'
    print(f'table={t} rows={c2} parity=OK')
fk_rows = dst.execute("""
  SELECT
    c.oid,
    c.conrelid::regclass::text,
    c.confrelid::regclass::text,
    array_agg(a.attname ORDER BY u.ord) AS cols,
    array_agg(af.attname ORDER BY uf.ord) AS pcols
  FROM pg_constraint c
  JOIN LATERAL unnest(c.conkey) WITH ORDINALITY AS u(attnum, ord) ON true
  JOIN LATERAL unnest(c.confkey) WITH ORDINALITY AS uf(attnum, ord) ON uf.ord = u.ord
  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = u.attnum
  JOIN pg_attribute af ON af.attrelid = c.confrelid AND af.attnum = uf.attnum
  WHERE c.contype = 'f'
  GROUP BY c.oid, c.conrelid, c.confrelid
""").fetchall()
fk_errors = 0
for _oid, tbl, ptbl, cols, pcols in fk_rows:
    on_clause = ' AND '.join(f'p."{pc}" = c."{col}"' for col, pc in zip(cols, pcols))
    nn_clause = ' AND '.join(f'c."{col}" IS NOT NULL' for col in cols)
    bad = dst.execute(f'SELECT COUNT(*) FROM {tbl} c LEFT JOIN {ptbl} p ON {on_clause} WHERE {nn_clause} AND p."{pcols[0]}" IS NULL').fetchone()[0]
    fk_errors += bad
assert fk_errors == 0, f'fk_errors={fk_errors}'
print(f'fk_constraints_checked={len(fk_rows)} fk_errors={fk_errors}')
src.close()
dst.close()
env = os.environ.copy()
env['DATABASE_URL'] = '$restoreUrl'
env['POI_HMAC_SECRET'] = 'restore_verify_secret_16chars'
env['TRUSTED_ORIGIN'] = 'http://127.0.0.1:18082'
proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '18082'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(3)
    r1 = urllib.request.urlopen('http://127.0.0.1:18082/health/live', timeout=5)
    r2 = urllib.request.urlopen('http://127.0.0.1:18082/health/ready', timeout=5)
    print('restored_app_health_live=', r1.status, r1.read().decode())
    print('restored_app_health_ready=', r2.status, r2.read().decode())
finally:
    proc.terminate()
    proc.wait(timeout=5)
"@
$pyVerify | .venv\Scripts\python.exe -
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$restoreWatch.Stop()
$sw.Stop()
& $psql $RestoreAdminUrl -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS $RestoreDbName;" | Out-Null

Write-Output "restore_plus_app_seconds=$([math]::Round($restoreWatch.Elapsed.TotalSeconds, 2))"
Write-Output "total_rto_seconds=$([math]::Round($sw.Elapsed.TotalSeconds, 2))"
Write-Output "rto_within_4h=$($sw.Elapsed.TotalSeconds -le 14400)"
