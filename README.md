# 🌄 Every light was waiting for you · a valley written in Python

*"POV: you said you wanted to see the mountains. He built you a whole valley."*

A glowing sunset valley built entirely in code. The camera falls through a sea of pink clouds, dives down to a winding river and skims over golden lotus, while lanterns rise into the evening sky and the mountains glow at the far end.

Made by **[@arpita_techai](https://instagram.com/arpita_techai)**.

## ✨ What's inside
- 🏔️ a whole landscape generated from noise: river bed, hills, snowy mountains
- 🌊 a river that mirrors the world above it, with a golden path of sunlight
- 🌸 cherry trees, cosmos, daisies, anemones, lupins and grass: every plant is a 3D model that moves in the wind and gives way when you walk through
- 🪷 lotus and lily pads, each one modelled, rocking on the water
- 🧚 a 3D fairy with a flower crown and a petal dress; she turns to you when she reads
- 🦋 butterflies, rising paper lanterns, falling petals, fireflies
- ☀️ a real sky: sunlight scattered by the air, clouds, sun shadows, light shining through petals and leaves
- 💧 clear water with ripples and foam that mirrors the world, wet stones, rain and mist
- 🌺 oleander bushes, rocks, stone landings with rope railings, old pines leaning over the river
- 🌙 a time bar: sunrise, day, sunset, and a night with moon, stars and milky way
- ☁️ the cloud sea you fall through at the beginning

Everything is drawn with **Python + ModernGL (OpenGL 3.3)**. The models come from Blender scripts in `tools/`.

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
- **top left corner** read the Google Sheet again · **speaker, top right** sound on / off · **bottom edge** time of day, and a round button for the opening flight
- keys, if you like: **W A S D** or arrows, **Shift** faster, **R** read the sheet, **M** sound

**Space** pause · **F** fullscreen · **Esc** close

## 2027: the year inside the valley
The Google Sheet «2027 Өөрийгөө туршиж үзэх жил» is the save file. The game only reads it.

| In the sheet | In the valley |
|---|---|
| `Өдрүүд`: «Хийсэн» ticked | one more of the 90 stone lanterns up the hill is lit |
| `Өдрүүд`: «Тэмдэглэл» written | a glowing lotus on the river; come close to read it |
| `Хүслүүд`: «Биелсэн» ticked | a bright star, a falling star at night and a rare flower |
| `Өдрүүд`: «Сэтгэл санаа» 1–5 | the weather: 4–5 clear water, sun and butterflies · 1–2 soft rain and mist |
| `Зорилгууд`: «Явц» | a light over the pavilion that grows; at 100% a column of light rises from the hilltop tower |
| `#зохиол` in a note | a white lantern in the garden of white roses, on the left bank |
| `#код` in a note | a star over the observatory, on the right bank |
| more than 3 days without a word | the light slowly fades |
| a new day arrives | light comes down on its lantern, a butterfly leads you there |

Four gates on the left bank open the four seasons: I blossom, II green, III gold, IV snow. The new season spreads over the valley as a wave of light
and climbs the big cherry tree on the island from its roots. Try it with made-up days: `python main.py --demo`

**The garden and the observatory** can open your own web pages: fly there, then click again. Write them in `places.txt` next to `main.py`:
```
garden = My stories | https://example.com
observatory = My work | https://example.com
```

**Connect the sheet (once):** in the sheet open Extensions → Apps Script, paste `sheet_link.gs`, run `tulhuur` once and copy the `?k=...` it prints.
Then Deploy → New deployment → Web app, *Execute as: Me*, *Who has access: Anyone*. Your private address is the one that ends in `/exec`, followed by `?k=...`:
save it in a file called `sheet_link.txt` next to `main.py`. Whoever has it can read your notes and write new ones, so keep it to yourself.
Without `?k=...` the address only tells how many lanterns are lit (`?p=too`) and the notes you tagged `#зохиол` (`?p=shiree`): that tag makes a note public.
`sheet_link.txt`, `save.json` and `places.txt` are in `.gitignore`.

**Write from your phone:** `letter/index.html` is a small page for the evening: two sentences, the mood, and a lantern to light. Put it on any https host,
open it and paste your private address once; it stays in that browser only.

## The 3D models
Everything is made in Blender, with vertex colours and no textures:
```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_models.py   # gates, lanterns, bridge ...
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_nature.py   # plants, animals, rocks, fairy
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P tools/build_places.py   # rose garden, observatory
```
They write `assets/models/*.obj` and `tools/*.blend`, which you can open and change by hand: export the changed object as OBJ
(Forward -Z, Up Y, Colors on, Triangulated) over the old file, and the open game shows it at once. Material `core` is the part that lights up.
The cherry tree and its climbing seasons come from "One tree · four seasons" by @arpita_techai.

Slow laptop? Lower the numbers in `QUALITY` at the top of `valley.py` (grass and flowers first), or `SHARP` in `main.py`.

## Save it as a video
```bash
python render.py              # valley.mp4, 1080 x 1350
python render.py 5.5 10.0     # stills at those seconds
```
(needs `ffmpeg` installed for the video)

## Files
- `story.py`: lanterns, letters, wishes, gates, fairy, butterfly
- `models.py`, `assets/models/`: the 3D models · `tools/`: makes them in Blender
- `diary.py`: reads the sheet and keeps the last copy · `sheet_link.gs`: the script for the sheet · `letter/`: the page for the phone
- `sound.py`: river, wind and bells, made from numbers
- `valley.py` — the whole world: land, river, camera journey, shaders
- `main.py` — opens the window
- `render.py` — saves video / stills
- `assets/` — models, stone and rope textures, the small lantern icon

## Change it
- the journey: edit `KEYS` in `valley.py` (time, distance down the river, height, where the camera looks)
- the river's path: `river_x()`
- how much of everything: `QUALITY`
