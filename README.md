# Költségimport

A Költségimport egy FastAPI-szolgáltatás, amely CSV-ben kapott kiadásokat
ellenőriz, SQLite-adatbázisba ment, és importonként, kategóriánként összesít.
Hibás adatsornál a válasz megadja a sorszámot. Az import egy tranzakció,
így sikertelen mentésnél a teljes művelet visszagördül.

## Helyi indítás

Előfeltétel a Docker és a Docker Compose. Windows alatt indítsd el a
Docker Desktopot, majd futtasd PowerShellben.

```powershell
git clone https://github.com/MedzsikChris/koltseg-import.git
cd koltseg-import
docker compose up --build --wait
Invoke-RestMethod http://127.0.0.1:8000/healthz
```

A várt válasz `status = ok`. A [Swagger felület](http://127.0.0.1:8000/docs)
a végpontokat is megmutatja. Az SQLite-adatbázis Docker-köteten tárolódik.

## Három felhasználói folyamat

### 1. Sikeres CSV-import

```powershell
$baseUrl = 'http://127.0.0.1:8000'
$csv = "date,category,amount_huf`n2026-12-04,food,1200`n2026-12-04,food,800`n"
$upload = Invoke-RestMethod -Uri "$baseUrl/imports" -Method Post `
    -ContentType 'text/csv' -Body $csv
$upload
```

A várt eredmény HTTP `201`, egy importazonosító és `row_count = 2`.

### 2. Összesítés lekérése

```powershell
Invoke-RestMethod "$baseUrl/imports/$($upload.id)/summary" |
    ConvertTo-Json -Depth 4
```

A várt összeg a `food` kategóriában `2000` Ft. Az automatizált teszt
új alkalmazáspéldányt indít ugyanazzal az adatbázisfájllal, majd ellenőrzi
az összesítést.

### 3. Hibás fájl javítása és újraküldése

```powershell
$invalidCsv = $csv.Replace(',800', ',abc')
try {
    $response = Invoke-RestMethod -Uri "$baseUrl/imports" -Method Post `
        -ContentType 'text/csv' -Body $invalidCsv -ErrorAction Stop
    throw 'A hibás CSV-t elfogadta az API.'
} catch {
    if ([int]$_.Exception.Response.StatusCode -ne 422) { throw }
    $_.ErrorDetails.Message
}

Invoke-RestMethod -Uri "$baseUrl/imports" -Method Post `
    -ContentType 'text/csv' -Body $csv
```

A hibás feltöltés HTTP `422`-t ad, a válasz a 3. sort jelöli meg.
A teszt ellenőrzi, hogy hibás import után mindkét adatbázistábla üres marad.
A javított fájl új importazonosítót kap.

## Tesztek

Python 3.12-vel, PowerShellből:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

A várt eredmény `7 passed`. A GitHub Actions a tesztek mellett felépíti és
elindítja a konténert, ellenőrzi a `/healthz` választ, Trivyvel vizsgálja
az image-et és a repository munkafájljait, majd feltölti a jelentést és
a CycloneDX SBOM-ot.

## Architektúra és kiadás

- **FastAPI és SQLite.** A CSV-validáció és a kategóriaösszesítés egy
  szolgáltatásban fut. Az SQLite egy helyi adatbázisfájlt igényel, ami
  megfelel az egy alkalmazáspéldányra méretezett rendszernek.
- **Compose és kind.** A Compose a helyi fejlesztői indítást kezeli.
  A kind klaszter konfigurációja a `deploy/kind.yaml` fájlban van.
  A staging és a prod közös Kubernetes-konfigurációból épül fel,
  külön névtérrel és külön SQLite-kötettel. A `Recreate` stratégia miatt
  verzióváltáskor egyszerre egy példány használja a környezet adatbázisát.
- **GitHub Actions, GHCR és Flux.** A verziócímke elindítja a kiadási
  folyamatot. A publikáló job az ellenőrzött image-et tölti fel a GHCR-be.
  A staging és a prod overlay image-digestet rögzít, amelyet a Flux
  a Gitből alkalmaz. Előléptetéskor ugyanaz a digest kerül át prodba,
  a visszagörgetést `git revert` indítja.
- **Titokkezelés.** A GitHub Actions beépített tokenje publikál a GHCR-be.
  A Kubernetes-manifeszt csak a `ghcr-pull` Secret nevére hivatkozik.
  A Flux olvasási jogosultságú SSH deploy key-jel éri el a repót.

## Megfigyelhetőség

```powershell
docker compose --profile monitoring up --build --wait
docker compose logs --no-log-prefix api | Select-String '"event": "csv_import"'
```

A [Prometheus](http://127.0.0.1:9090/targets) az API `/metrics` végpontját
olvassa. A [Grafana dashboard](http://127.0.0.1:3000/d/koltseg-import/koltsegimport)
a HTTP-státuszokat és a két szolgáltatási mutatót jeleníti meg.

| Mutató (SLI) | Cél (SLO), 30 napos ablakban |
|---|---:|
| A `2xx` válaszok aránya a `2xx` és `5xx` válaszokon belül | Legalább 99% |
| Az 500 ms-on belül feldolgozott sikeres importok aránya | Legalább 95% |

A hibás CSV miatti `422` válasz külön idősoron látszik. A bemutató
mérés ötpereces ablakon, helyi mintaforgalommal készült.

## Helyreállítás és ellenőrzött eredmények

A `scripts/sqlite_copy.py` az SQLite saját mentési funkciójával készít
másolatot, ellenőrzi a fájl épségét, és meglévő célfájl esetén megáll.

- **Friss klónból indítás.** A `43cb4bb` commitból, új Compose-projektben
  és build-cache nélkül indított API `healthy` lett. A mintaimport
  összesítése `food: 2000` volt.
- **Adat-visszaállítás.** Új Compose-kötetre betöltött mentésből az API
  visszaadta a `recovery-proof: 2400` eredményt.
- **Verzió-visszagörgetés.** A [`734967e` előléptetés](https://github.com/MedzsikChris/koltseg-import/commit/734967e)
  után a [`d12df12` revert](https://github.com/MedzsikChris/koltseg-import/commit/d12df12)
  visszaállította a prod környezetben a `v1.0.1` image digestjét.

## További dokumentáció

- [Üzemeltetési leírás](docs/uzemeltetes.md)
- [Beadási bizonyítékok és AI-használat](docs/bizonyitekok.md)