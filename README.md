# Tideline backend example

A small backend for [Tideline](https://github.com/Anteikul/tideline), the pixel art word dive inspired by [Krillion](https://krillion.io/). It picks questions, runs the 30-second clock, checks answers and adds up the depth. Everything is in [server.py](server.py), written in Python with no packages to install. Take it as a starting point for your own.

[Česky](README.cs.md)

## Run it

With Docker and Compose v2, one command starts this backend together with the game.

```sh
git clone https://github.com/Anteikul/tideline-backend.git
cd tideline-backend
docker compose up --build --wait
```

Open [http://127.0.0.1:3187](http://127.0.0.1:3187). If that port is taken, run `TIDELINE_PORT=4187 docker compose up --build --wait` and open port 4187 instead.

<details>
<summary><strong>Without Docker</strong></summary>

You need Python 3.10 or newer and Node.js 22 or newer. Start the backend in this folder.

```sh
python3 server.py
```

Then start the game in a second terminal, in a folder with [Tideline](https://github.com/Anteikul/tideline).

```sh
TIDELINE_BACKEND_URL=http://127.0.0.1:8080/api node server.mjs
```

</details>

## Add your own questions

Edit [questions.json](questions.json) and run the start command again. Each question has six rows of answers, from the most common at 200 m to the rarest at 2,200 m.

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

- Separate different names of the same answer with `/`. The game shows the name the player typed, spelled the way you wrote it.
- Capitals, spaces, punctuation and accents don’t matter.
- English text is required. Players in Czech, Slovak, German or Polish see English wherever you leave out `cs`, `sk`, `de` or `pl`.
- Keep at least five questions. Each dive draws five at random.

The server won’t start if something is missing or an answer appears twice, and it tells you which question to fix.

**Using AI?** [PROMPT.md](PROMPT.md) has a prompt that returns questions in this format and a second one that checks them.

## Change the rules

| You want to | Change |
| --- | --- |
| Forgive typos, look answers up in a database or ask another service | `check_answer` |
| Load questions from somewhere else or pick a daily set | `load_questions` and `Game.__init__` |
| Change the depth of each tier | `METRES`, six increasing whole numbers up to 2200 |
| Keep games after a restart | `Backend`, which now holds them in memory |

The frontend expects five questions, 30 seconds each and six tiers, so keep those.

## How it talks to the game

The browser talks to the Tideline server, which passes two requests on to this backend. Both return the whole state of the dive.

1. `POST /api/start` creates a dive. The clock isn’t running yet.
2. `POST /api/play` with `ready` opens the question and starts the clock.
3. `POST /api/play` with `answer` checks a guess. A wrong one can be followed by another until time runs out.
4. `POST /api/play` with `next` moves on after a catch or a timeout.

The browser never receives the list of answers, and the clock runs on the server. All fields are described in the [Tideline API guide](https://github.com/Anteikul/tideline/blob/main/docs/backend.md), so you can write the same thing in any language.

## Before you go public

- Only put the Tideline server on the internet, behind a proxy with HTTPS. This backend has no HTTPS or request limits of its own, so leave it on the internal network, as in [compose.yaml](compose.yaml).
- Games live in the memory of one process. A restart ends them, and two copies of the backend don’t share them.
- Players behind the same proxy share the Tideline server’s request limit. Set limits per player at the proxy.

## Tests

```sh
python3 -m unittest
```

## License

The same [non-commercial license](LICENSE.md) as Tideline. Use it, change it and host it, but keep the game free.
