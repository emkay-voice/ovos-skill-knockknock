# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-knockknock/main/icon.png' card_color='#F25C54' width='50' height='50' style='vertical-align:bottom'/> Knock knock

Knock knock and other jokes, and riddles, told as a game – and add your own. Tell it a joke and who taught it, and next time it says *"this one's from Sofie!"*. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

> **Alpha** – out and in the store, still young. Tell us what you think.

## Examples

- "Tell me a joke"
- "Tell me a knock knock joke"
- "Knock knock" – it plays along: *"Who's there?"* … *"Lettuce who?"* … laughs, and asks to keep it
- "I want to teach you a joke"
- "Tell me a joke from Sofie"
- "Tell me a nerd joke"
- "How many jokes do you know?"
- "Tell me a riddle" – *"What has four legs but can't walk?"* – two guesses, then the answer
- "I have a riddle for you" – it tries, gives up, and learns it
- "That wasn't funny" – it won't tell that one again; "that was funny" – it comes up more often
- "Forget that joke" – right after one you didn't like

## How it works

**Jokes as a game.** A knock-knock joke waits for you to say *"who's there?"* and *"… who?"*. A joke that is a question waits for your guess before the punchline – *"You knew it!"* if you did. After the punchline comes a little drum, *ba-dum-tss*, when [ovos-phal-plugin-midi](https://github.com/emkay-voice/ovos-phal-plugin-midi) is installed.

**Teach it your own.** Say *"knock knock"* and tell it a knock-knock joke, or say *"I want to teach you a joke"* and tell it how it starts and what the punchline is (*"that's it"* for a one-liner). It laughs, asks who taught it, and keeps it. A joke the family taught comes up often, with its name: *"Sofie taught me this one."*

- **Your devices share them.** With [My Emkay](https://github.com/emkay-voice/ovos-PHAL-plugin-sync), a joke taught to the kitchen Emkay is known in the bedroom too. Without it, the jokes stay on the device.
- **Nothing rude is learned.** What is taught is checked against the word lists of [ovos-good-manners-pipeline-plugin](https://github.com/OpenVoiceOS/ovos-good-manners-pipeline-plugin), when it is installed.
- **"Forget that joke"** right after a joke: a taught one is forgotten (on every device), one it came with is not told again. The control panel can bring it back.

**Riddles.** *"Tell me a riddle"*: it asks, and waits for your guess. A wrong guess gets one more try, *"I don't know"* gets the answer. Riddles whose answer is a thing (a table, a towel, a candle …) work in every language, so every language has the same 38. Tell it one of yours (*"I have a riddle for you"*): it gives up, asks the answer and keeps it, like a joke.

**"That wasn't funny"** right after a joke: it isn't told again – on all your devices with My Emkay. **"That was funny"**: it comes up more often.

**The face plays along.** On a screen with [ovos-gui-web](https://github.com/emkay-voice/ovos-gui-web) the face looks at the door at *"Knock knock!"*, raises an eyebrow at the name, laughs at the punchline (a nerd joke gets the crazy face), thinks along while you guess a riddle and is proud when you get it. It is one `ovos.face.expression` message at each moment, for a few seconds – a GUI without faces just ignores it.

**What it tells, and when.** It doesn't repeat a joke until most of the others have been told. Christmas jokes come in December, spooky ones in October, and nerd jokes only when you ask for one (or switch them on in the mix).

## Settings

On the skill's page in the control panel (*Knock knock*):

- teach a joke by typing it, and see, forget or download the jokes the family taught – as a file to keep or bring back later
- the jokes it won't tell, with *Tell it again*
- the two settings below

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-knockknock.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `rimshot` | `true` | Ba-dum-tss after the punchline. Needs [ovos-phal-plugin-midi](https://github.com/emkay-voice/ovos-phal-plugin-midi) |
| `nerd` | `false` | Nerd jokes in the mix. Off, they come only when you ask for one |

For example, with nerd jokes and no drum:

```json
{
  "rimshot": false,
  "nerd": true
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work at once.

## Languages

Everything it says and hears is in all of Emkay's languages: ca-ES, da-DK, de-DE, en-US, es-ES, eu-ES, fr-FR, gl-ES, it-IT, nb-NO, nl-NL, pt-BR, pt-PT and sv-SE. English is the original; the rest are machine translated – corrections are very welcome, via [OVOS Localize](https://openvoiceos.github.io/ovos-localize/) or a pull request.

Jokes are another matter: most of them are wordplay, and wordplay doesn't translate. So:

| Language | Jokes | Riddles |
|---|---|---|
| English | 191 – JokeAPI's (puns, nerd, Christmas, spooky), 17 traditional knock-knock jokes and 28 folk jokes | 38 |
| German | 63 – JokeAPI's, and the translated ones | 38 |
| Danish | 51 – the translated ones and 12 Danish children's classics (*"Hvad er gult og kan ikke svømme?"*) | 38 |
| Spanish | 44 – JokeAPI's, and the translated ones | 38 |
| The others | 39 – the translated ones | 38 |

The translated ones are the jokes that don't hang on a play on words: 11 of JokeAPI's and 28 folk jokes (*"Waiter, there's a fly in my soup!"*, the elephant jokes, *"Doctor, doctor …"*).

Every language grows with the jokes your family teaches it. Knock-knock jokes in other languages than English come from you.

## Where the jokes come from

- **[JokeAPI](https://github.com/Sv443-Network/JokeAPI)** by Sv443 (MIT). Only the jokes JokeAPI marks *safe* with no flags, and of those not the ones about grown-up themes, people's looks, nations or death – this is a family assistant. They are in [jokes/](https://github.com/emkay-voice/ovos-skill-knockknock/blob/main/jokes) and work offline; [tools/jokeapi.py](https://github.com/emkay-voice/ovos-skill-knockknock/blob/main/tools/jokeapi.py) fetches and filters them again.
- **Traditional knock-knock jokes** (Lettuce, Boo, Interrupting cow …) – folklore, nobody's.
- **Folk jokes and riddles** (ids `f-` and `g-`) – the old ones everybody knows, retold, nobody's; written in English and translated. The riddles are the kind found in the old riddle books for children.
- **Danish children's classics** (ids `dk-`) – folklore, not yet read through by a Dane.
- **Translated**: eleven of JokeAPI's that don't hang on a play on words (ids `t-<JokeAPI id>`).

## Development

```
pip install -e ".[test]"
pytest tests
python tools/golden.py     # test/end2end/golden_utterances_<lang>.jsonl from the .intent files
python tools/jokeapi.py    # JokeAPI's jokes into jokes/<lang>.json
```

## Category

**Entertainment**

## Tags

#jokes #knockknock #fun #kids #family #offline

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-knockknock/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.

The jokes from JokeAPI are © Sven Fehler & The Sv443 Network, MIT License.
