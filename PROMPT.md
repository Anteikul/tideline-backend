# Write questions with AI

Copy the first prompt into ChatGPT, Claude, Gemini or another assistant and fill in the first three lines. Ask for one to three topics at a time. Longer batches tend to come back with fewer answers and more mistakes.

## 1. Create questions

````text
Topics: an animal that lives in the sea; a board game; a European river
Languages: en, cs
Answers per topic: at least 60, or every answer if fewer exist

Write questions for Tideline, a word game. The player sees a question, types one
answer and has 30 seconds. Any correct answer counts, and rarer answers score more.

Return a JSON array with one object per topic, in exactly this shape:

[
  {
    "question": {
      "en": "Name a planet in our solar system.",
      "cs": "Jmenuj planetu Sluneční soustavy."
    },
    "answers": [
      ["Earth/Země", "Mars"],
      ["Jupiter", "Saturn"],
      ["Venus/Venuše"],
      ["Mercury/Merkur"],
      ["Neptune/Neptun"],
      ["Uranus/Uran"]
    ]
  }
]

Questions
- "en" is required. Add every other language from the list above. Supported
  codes are en, cs, sk, de and pl.
- Ask for one thing in one short sentence that can be answered in a few words.
- Make it clear what counts. "Name a European river" is better than "Name a river
  you like".

Answers
- "answers" always has exactly six rows, ordered by how likely an ordinary player
  is to think of the answer within 30 seconds:
  1. the first thing most people say
  2. well known
  3. takes a moment
  4. known to people interested in the topic
  5. known to enthusiasts
  6. correct, but hardly anyone would think of it
- Judge rarity by how often people would say it, not by how rare the thing is.
- Every row needs at least one answer. Later rows can be longer than the first ones.
- Each string is one answer. Put its other names after slashes: the name in each
  language, common short forms, surnames, older names and usual alternative
  spellings, for example "Leonardo da Vinci/da Vinci/Leonardo".
- Include answers that are correct even if they are not the most typical example.
  Leonardo da Vinci also counts as an architect.
- Capitals, accents, spaces and punctuation are ignored when answers are compared,
  so don't add variants that differ only in those.
- Within one topic, no name may appear in two different answers. If a short form
  could mean two of them, leave it out of both.
- Each name has at most 90 characters and contains no slash of its own.
- Use only facts you are sure of. Leave out anything doubtful or made up.

Before you reply, check that every topic has six rows, that no name repeats within
a topic and that the JSON is valid. Return only the JSON.
````

## 2. Check the result

AI makes mistakes, so have the questions checked in a new chat. Paste this prompt with the JSON below it.

````text
Check these questions for a word game. Players type one answer, and a correct answer
that is missing from the list is the worst thing that can happen to them.

For each topic, look for
- well-known correct answers that are missing
- missing short forms, surnames, translations and alternative names
- answers that are wrong or don't fit the question
- answers in the wrong row, where row 1 is what most people say first and row 6 is
  what hardly anyone would think of
- a name that appears in two different answers of one topic

List what you changed and why, then return the whole corrected JSON in the same shape.
````

## 3. Add them to the game

Put the new objects into the array in [questions.json](questions.json), separated by commas, or replace the file. Then test it.

```sh
python3 server.py
```

The server either starts or tells you which question to fix. It checks the format, not the facts, so look through the answers before you publish them.
