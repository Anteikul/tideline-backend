# Ukázkový backend pro Tideline

Malý backend pro [Tideline](https://github.com/Anteikul/tideline), pixelartovou vědomostní hru pod hladinou inspirovanou hrou [Krillion](https://krillion.io/). Vybírá otázky, hlídá 15 sekund na odpověď, kontroluje odpovědi a počítá hloubku. Celý je v souboru [server.py](server.py), napsaný v Pythonu a bez balíčků k instalaci. Vezmi si ho jako základ pro vlastní.

[English](README.md)

## Spuštění

S Dockerem a Compose v2 stačí jeden příkaz, který spustí backend i hru.

```sh
git clone https://github.com/Anteikul/tideline-backend.git
cd tideline-backend
docker compose up --build --wait
```

Otevři [http://127.0.0.1:3187](http://127.0.0.1:3187). Pokud je port obsazený, spusť `TIDELINE_PORT=4187 docker compose up --build --wait` a otevři port 4187.

<details>
<summary><strong>Bez Dockeru</strong></summary>

Potřebuješ Python 3.10 nebo novější a Node.js 22 nebo novější. V této složce spusť backend.

```sh
python3 server.py
```

V druhém terminálu pak spusť hru ze složky s [Tideline](https://github.com/Anteikul/tideline).

```sh
TIDELINE_BACKEND_URL=http://127.0.0.1:8080/api node server.mjs
```

</details>

## Vlastní otázky

Uprav [questions.json](questions.json) a znovu spusť stejný příkaz. Každá otázka má šest řádků odpovědí, od nejběžnějších za 200 m po nejvzácnější za 2 200 m.

```json
{
  "question": {"en": "Name a planet in our solar system.", "cs": "Jmenuj planetu Sluneční soustavy."},
  "answers": [
    ["Earth/Země", "Mars"],
    ["Jupiter", "Saturn"],
    ["Venus/Venuše"],
    ["Mercury/Merkur"],
    ["Neptune/Neptun"],
    ["Uranus/Uran"]
  ]
}
```

- Různé názvy stejné odpovědi odděluj lomítkem. Hra ukáže ten, který hráč napsal, v podobě zapsané tady.
- Na velikosti písmen, mezerách, interpunkci a diakritice nezáleží.
- Anglický text je povinný. Kde chybí `cs`, `sk`, `de` nebo `pl`, uvidí hráči v daném jazyce angličtinu.
- Nech v souboru aspoň pět otázek. Každá hra jich pět náhodně vylosuje.

Když něco chybí nebo se odpověď opakuje, server se nespustí a napíše, u které otázky je chyba.

**Chceš otázky od AI?** V [PROMPT.md](PROMPT.md) je prompt, který je vrátí rovnou v tomhle formátu, a druhý na jejich kontrolu. Jsou anglicky, otázky ale umí česky, stačí vyplnit první tři řádky.

## Vlastní pravidla

| Co chceš | Co upravit |
| --- | --- |
| Odpouštět překlepy, hledat odpovědi v databázi nebo se ptát jiné služby | `check_answer` |
| Brát otázky odjinud nebo mít každý den jinou pětici | `load_questions` a `Game.__init__` |
| Změnit hloubku jednotlivých stupňů | `METRES`, šest rostoucích celých čísel do 2200 |
| Zachovat rozehrané hry po restartu | `Backend`, který je teď drží v paměti |

Hra počítá s pěti otázkami, 15 sekundami na každou a šesti stupni, ty proto neměň.

## Jak se domlouvá s hrou

Prohlížeč mluví se serverem Tideline a ten tomuto backendu předává dva požadavky. Oba vracejí celý stav hry.

1. `POST /api/start` založí hru. Čas ještě neběží.
2. `POST /api/play` s akcí `ready` otevře otázku a spustí čas.
3. `POST /api/play` s akcí `answer` zkontroluje odpověď. Po špatné může hráč zkoušet dál, dokud nevyprší čas.
4. `POST /api/play` s akcí `next` po uznané odpovědi nebo vypršení času přejde dál.

Prohlížeč nikdy nedostane seznam odpovědí a čas běží na serveru. Všechna pole popisuje [návod k API Tideline](https://github.com/Anteikul/tideline/blob/main/docs/backend.md) (anglicky), takže si totéž můžeš napsat v jakémkoli jazyce.

## Než hru zveřejníš

- Na internet pusť jen server Tideline, za proxy s HTTPS. Backend sám HTTPS ani limity požadavků nemá, nech ho proto ve vnitřní síti jako v [compose.yaml](compose.yaml).
- Rozehrané hry jsou v paměti jednoho procesu. Restart je ukončí a dvě kopie backendu je nesdílejí.
- Hráči za stejnou proxy mají u serveru Tideline společný limit požadavků. Limity na jednotlivé hráče nastav v proxy.

## Testy

```sh
python3 -m unittest
```

## Licence

Stejná [nekomerční licence](LICENSE.md) jako u Tideline. Backend můžeš používat, měnit i provozovat, hra ale musí zůstat zdarma.
