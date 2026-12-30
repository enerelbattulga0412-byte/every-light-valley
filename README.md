# 🌄 Every light was waiting for you · a valley written in Python

*"POV: you said you wanted to see the mountains. He built you a whole valley."*

A glowing sunset valley built entirely in code. The camera falls through a sea of pink clouds, dives down to a winding river and skims over golden lotus, while lanterns rise into the evening sky and the mountains glow at the far end.

Made by **[@arpita_techai](https://instagram.com/arpita_techai)**.

## ✨ What's inside
- 🏔️ a whole landscape generated from noise: river bed, hills, snowy mountains
- 🌊 a river that mirrors the world above it, with a golden path of sunlight
- 🌸 19 cherry trees, 80,000 flowers and 220,000 blades of grass that move in the wind
- 🪷 800 lotus with a golden shine that travels over every petal, and lily pads
- 💧 clear turquoise water with a sunlit river bed, wind ripples and foam along the banks
- 🌺 oleander bushes, mossy rocks, stone landings with rope railings, old pines leaning over the river
- 🌼 the flowers of floating-flower-garden along both banks: four shapes, six colours, blinking like fairy lights; click the bank to walk among them
- 🌙 a time bar: sunrise, day, sunset, and a night with moon, stars and milky way
- 🏮 420 lanterns rising into the sky, 5,000 fireflies, 150 butterflies, falling petals
- ☁️ the cloud sea you fall through, bloom and sun rays at the end

Everything is drawn with **Python + ModernGL (OpenGL 3.3)**. The only images are a few painted sprites (flower, lotus, cherry blossom, lantern, butterfly) and the sunset sky in `assets/`.

## Run it
You need **Python 3.10+**.

```bash
cd every-light-valley
pip install -r requirements.txt
python main.py
```

The opening flight brings you down to the river, then you travel by yourself, like in a video game:

- **hold the left button** fly forward, steer with the mouse (hold longer = faster) · **hold the right button** go back
- **move the mouse** look around · **wheel** rise / come down
- **click** a glowing lotus, a stone lantern, a rare flower or a season gate: the fairy goes there
- **top left corner** read the Google Sheet again · **bottom edge** time of day, and a round button for the opening flight
- keys, if you like: **W A S D** or arrows, **Shift** faster, **R** read the sheet, **M** sound

**Space** pause · **F** fullscreen · **Esc** close

## 2027: the year inside the valley
The Google Sheet «2027 Өөрийгөө туршиж үзэх жил» is the save file. The game only reads it.

| In the sheet | In the valley |
|---|---|
| `Өдрүүд`: «Хийсэн» ticked | one more of the 90 stone lanterns up the hill is lit |
| `Өдрүүд`: «Тэмдэглэл» written | a glowing lotus on the river; come close to read it |
| `Хүслүүд`: «Биелсэн» ticked | a bright star, a falling star at night and a rare flower |
| more than 3 days without a word | the light slowly fades |
| a new day arrives | light comes down on its lantern, a butterfly leads you there |

Four gates on the left bank open the four seasons. Try it with made-up days: `python main.py --demo`

**Connect the sheet (once):** in the sheet open Extensions → Apps Script, paste `sheet_link.gs`, then Deploy → New deployment → Web app,
*Execute as: Me*, *Who has access: Anyone*. Save the address that ends in `/exec` in a file called `sheet_link.txt` next to `main.py`.
Anyone who has that address can read your notes, so keep it to yourself. `sheet_link.txt` and `save.json` are in `.gitignore`.

Slow laptop? Lower the numbers in `QUALITY` at the top of `valley.py` (grass and flowers first).

## Save it as a video
```bash
python render.py              # valley.mp4, 1080 x 1350
python render.py 5.5 10.0     # stills at those seconds
```
(needs `ffmpeg` installed for the video)

## Files
- `story.py`: lanterns, letters, wishes, gates, fairy, butterfly
- `diary.py`: reads the sheet and keeps the last copy · `sheet_link.gs`: the script for the sheet
- `sound.py`: river, wind and bells, made from numbers
- `valley.py` — the whole world: land, river, camera journey, shaders
- `main.py` — opens the window
- `render.py` — saves video / stills
- `assets/` — the painted sprites and the sunset sky

## Change it
- the journey: edit `KEYS` in `valley.py` (time, distance down the river, height, where the camera looks)
- the river's path: `river_x()`
- how much of everything: `QUALITY`
