# Beadási bizonyítékok

| Ellenőrzés | Megfigyelt eredmény | Bizonyíték |
|---|---|---|
| CI és tesztek | 7 teszt sikeres, a konténeres health check zöld | [Sikeres CI-futás](https://github.com/MedzsikChris/koltseg-import/actions/runs/47407876954) |
| Biztonsági vizsgálat és SBOM | A Trivy javítható Debian-csomaghibákat talált. A frissítés után az ellenőrzés átment. | [Javítás előtti vizsgálat](https://github.com/MedzsikChris/koltseg-import/actions/runs/47177293800) · [Javítás utáni vizsgálat és `security-reports` artifact](https://github.com/MedzsikChris/koltseg-import/actions/runs/47178203234) |
| Verziózott kiadás | A `v1.0.2` workflow publikálta az ellenőrzött image-et a GHCR-be | [`v1.0.2` kiadási futás](https://github.com/MedzsikChris/koltseg-import/actions/runs/47196529623) · `sha256:cfd7ce9d32e0e3639c09349dcf9d48a7a26a0e0c31ef82eb6c5eeb2b5a1d6677` |
| Két környezet | A staging és a prod PVC-je `Bound`, eltérő kötetazonosítóval | [Kubernetes és Flux kimenet](evidence/kubernetes.txt) |
| GitOps és rollback | Mindhárom Flux Kustomization kész. A prod Gitből visszaállt `v1.0.1`-re. | [Előléptetés](https://github.com/MedzsikChris/koltseg-import/commit/734967e) · [Visszagörgetés](https://github.com/MedzsikChris/koltseg-import/commit/d12df12) · [Kubernetes és Flux kimenet](evidence/kubernetes.txt) |
| Megfigyelhetőség | A Grafana megjelenítette a `201` és `422` válaszokat és az ötperces SLI-mérést. | [Grafana dashboard](evidence/grafana.png) · [JSON importnapló](evidence/import-log.txt) |
| Adat-visszaállítás | Az új kötetre visszaállított API-ból `recovery-proof: 2400` olvasható ki | [SQLite-visszaállítás és az API ellenőrzése](evidence/restore.txt) |
| Friss klónból indítás | A `43cb4bb` commitból cache nélkül felépített API `healthy`, az összesítés `food: 2000` | [Friss klón, konténerállapot és API-válasz](evidence/clean-clone.txt) |

## AI-használat szakmai ellenőrzése

| AI-javaslat | Hogyan ellenőriztem | Döntésem |
|---|---|---|
| A teljes CSV ellenőrzése mentés előtt | Hibás utolsó sorral futtattam a tesztet. Az API `422`-t adott, és mindkét tábla üres maradt. | Elfogadtam. |
| Debian slim alapimage használata | A Trivy javítható `HIGH` találatokat jelzett. A rendszercsomagok frissítése után újra lefuttattam ugyanazt az ellenőrzést. | A Dockerfile-t célzott csomagfrissítéssel módosítottam. |
| Mentés az SQLite backup funkciójával | Külön Compose-kötetre töltöttem vissza a mentést, majd az API-n ellenőriztem a `2400` Ft-os összeget. | A kipróbált eljárást megtartottam. |