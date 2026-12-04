# Üzemeltetési leírás

## Helyi klaszter felépítése

Előfeltétel a futó Docker Desktop, a `kubectl`, a kind v0.33.0 és a Flux
v2.10.1. A példák a korábban telepített Windowsos binárisok teljes
útvonalát használják. A parancsokat a repository gyökeréből futtasd.

```powershell
$kindExe = Join-Path $env:LOCALAPPDATA 'Programs\kind-v0.33.0\kind.exe'
$fluxExe = Join-Path $env:LOCALAPPDATA 'Programs\flux-v2.10.1\flux.exe'
$context = 'kind-koltseg-import'

& $kindExe create cluster --config .\deploy\kind.yaml --wait 120s
kubectl --context $context get nodes
kubectl --context $context apply -f .\deploy\staging\namespace.yaml -f .\deploy\prod\namespace.yaml
```

A node állapota legyen `Ready`. A privát GHCR-image letöltéséhez mindkét
névtérben kell egy `ghcr-pull` nevű Secret. A helyi parancs egy klasszikus,
`read:packages` jogosultságú GitHub tokent kér rejtett bevitellel.

```powershell
$registryToken = Read-Host 'GHCR olvasási token' -AsSecureString
$credentials = [System.Net.NetworkCredential]::new('MedzsikChris', $registryToken)
$auth = [Convert]::ToBase64String(
    [Text.Encoding]::UTF8.GetBytes("$($credentials.UserName):$($credentials.Password)")
)
$config = @{auths = @{'ghcr.io' = @{auth = $auth}}} | ConvertTo-Json -Depth 4 -Compress
$encodedConfig = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($config))

try {
    foreach ($namespace in 'koltseg-staging', 'koltseg-prod') {
        @{
            apiVersion = 'v1'
            kind = 'Secret'
            metadata = @{name = 'ghcr-pull'; namespace = $namespace}
            type = 'kubernetes.io/dockerconfigjson'
            data = @{'.dockerconfigjson' = $encodedConfig}
        } | ConvertTo-Json -Depth 5 |
            kubectl --context $context apply --server-side -f -
        if ($LASTEXITCODE -ne 0) { throw "A registry Secret létrehozása sikertelen: $namespace" }
    }
} finally {
    Remove-Variable registryToken, credentials, auth, config, encodedConfig
}
```

A Flux bootstraphoz külön, a `koltseg-import` repóra korlátozott
fine-grained token szükséges. A `Contents` és az `Administration` jog
`Read and write`, a `Metadata` jog `Read-only`. A Flux a telepítés után
olvasási jogosultságú SSH deploy key-jel éri el a Git-repót.

```powershell
& $fluxExe check --pre --context $context
$bootstrapToken = Read-Host 'Flux bootstrap GitHub token' -AsSecureString
$previousToken = $env:GITHUB_TOKEN
try {
    $env:GITHUB_TOKEN = [System.Net.NetworkCredential]::new('', $bootstrapToken).Password
    & $fluxExe bootstrap github --owner=MedzsikChris --repository=koltseg-import `
        --branch=main --path=clusters/kind --personal --token-auth=false `
        --components=source-controller,kustomize-controller --version=v2.10.1 `
        --context=$context
    if ($LASTEXITCODE -ne 0) { throw 'A Flux bootstrap sikertelen.' }
} finally {
    $env:GITHUB_TOKEN = $previousToken
    Remove-Variable bootstrapToken, previousToken
}

git pull --ff-only
& $fluxExe get kustomizations --context $context -n flux-system
kubectl --context $context get pvc -A
```

A két alkalmazás Kustomization állapota legyen `Ready=True`, a két
`expenses-data` kötet pedig `Bound`, eltérő kötetazonosítóval.

Ha a Windows nem tudja megnyitni a kind API hostportját, a futó
control-plane konténerből is lekérdezhető a klaszter.

```powershell
docker exec koltseg-import-control-plane kubectl --kubeconfig=/etc/kubernetes/admin.conf get nodes
```

## Kiadás, előléptetés és visszagörgetés

1. A kiadandó commitra készíts `v` előtagú verziócímkét, és töltsd fel.
2. Várd meg a címkés workflow `checks` és `publish` jobjának sikerét.
   A `Publish image to GHCR` naplójából másold ki az OCI digestet.
3. Írd a digestet a `deploy/staging/kustomization.yaml` fájlba, commitold
   és töltsd fel. A Flux szinkronja után ellenőrizd a staging rolloutját.
4. Ugyanezt a digestet írd a `deploy/prod/kustomization.yaml` fájlba.
   Mentsd el az előléptetési commit azonosítóját és a prod rollout kimenetét.
5. A rollbackhez futtasd a `git revert --no-edit` parancsot az
   előléptetési commit azonosítójával, majd a `git push`-t.
   Ellenőrizd, hogy a prod visszatért az előző digestre.

A Flux időszakosan szinkronizál. A próba során a prod azonnali
szinkronizálása és ellenőrzése így futtatható.

```powershell
& $fluxExe reconcile kustomization koltseg-prod --with-source --context $context
kubectl --context $context -n koltseg-prod rollout status deployment/koltseg-import --timeout=120s
kubectl --context $context -n koltseg-prod get deployment koltseg-import `
    -o 'jsonpath={.spec.template.spec.containers[0].image}'
```

## SQLite-mentés és visszaállítás

A próba forrása a `8000`-es porton futó Compose API. A script olvasható
SQLite-másolatot készít és ellenőrzi a fájl épségét. A mentés a konténer
kötetéről a Windows gépre kerül, majd egy új Compose-projekt saját
kötetére töltjük vissza. A példában a cél API portja `8004`.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmssfff'
$restoreProject = "koltseg-restore-$stamp"
$restorePort = '8004'
$backupDir = Join-Path $env:LOCALAPPDATA 'koltseg-import-recovery'
$backupName = "expenses-$stamp.db"
$containerBackup = "/data/$backupName"
$localBackup = Join-Path $backupDir $backupName
$script = Get-Content -Raw -LiteralPath .\scripts\sqlite_copy.py
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$csv = "date,category,amount_huf`n2026-12-04,recovery-proof,2400`n"
$upload = Invoke-RestMethod 'http://127.0.0.1:8000/imports' -Method Post `
    -ContentType 'text/csv' -Body $csv -ErrorAction Stop

$script | docker compose exec -T api python - /data/expenses.db $containerBackup
if ($LASTEXITCODE -ne 0) { throw 'A mentés sikertelen.' }

docker compose cp "api:$containerBackup" $localBackup
if ($LASTEXITCODE -ne 0) { throw 'A mentés kimásolása sikertelen.' }

$script | docker compose -p $restoreProject run --build --rm --no-deps -T `
    --volume "${backupDir}:/backup:ro" api python - "/backup/$backupName" /data/expenses.db
if ($LASTEXITCODE -ne 0) { throw 'A visszaállítás sikertelen.' }

$previousPort = $env:EXPENSES_HOST_PORT
try {
    $env:EXPENSES_HOST_PORT = $restorePort
    docker compose -p $restoreProject up --wait api
    if ($LASTEXITCODE -ne 0) { throw 'A visszaállított API nem indult el.' }

    $summary = Invoke-RestMethod "http://127.0.0.1:${restorePort}/imports/$($upload.id)/summary" `
        -ErrorAction Stop
    if ($summary.id -ne $upload.id -or $summary.totals_huf.'recovery-proof' -ne 2400) {
        throw 'A visszaállított import eltér a várttól.'
    }
    $summary | ConvertTo-Json -Depth 4
} finally {
    $env:EXPENSES_HOST_PORT = $previousPort
}
```

A próba várt eredménye egy `healthy` célkonténer és a `recovery-proof`
kategóriában `2400` Ft. A mentett eredmények a
[bizonyítékjegyzékben](bizonyitekok.md) találhatók.