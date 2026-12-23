# MoodTunes

A Python app that reads your facial expression and composes music to match, live.
One code base is packaged as an Android app and runs in the browser.

![The app recognising a smile](docs/screenshot.png)

[קריאה בעברית](README.he.md)

## How it works

```
camera ──> imaging ──> vision ──────────> mood ──────> player
           decode      cascade  (face)    calibrate    music (compose)
           resize      network  (emotion) smooth       instruments (synthesise)
```

Common face libraries such as OpenCV, TensorFlow and MediaPipe are hard to ship to both Android and the
browser. MoodTunes runs its models on NumPy alone:

- **Face and eye detection:** the Viola-Jones algorithm, with all windows of one scale tested together as arrays.
- **Expression recognition:** inference for a 58,000-parameter convolutional network. Its output matched
  TensorFlow to within 1e-6.
- **Mood:** calibrates to the user's resting face, smooths the scores and ignores blinks, so the music does not flicker.
- **Music:** chords, bass, drums and melody are composed and synthesised in code. There are no audio files.

## Project layout

| Module | Role |
|---|---|
| `app.py` | Connects the camera, the face reader, the music and the screen |
| `views.py`, `state.py`, `strings.py` | Screens, app state, Hebrew and English texts |
| `vision.py` | Finds and follows a face, and reads it |
| `cascade.py`, `network.py` | Detector and neural network |
| `decoding.py`, `imaging.py` | Picture decoding on a device or in a browser, image helpers |
| `mood.py` | Turns expression probabilities into a stable mood |
| `music.py`, `instruments.py` | Composition and synthesis |
| `camera.py`, `player.py`, `runtime.py` | Device camera, audio, platform differences |

The interface is built with [Flet](https://flet.dev).

## Run it

Python 3.12 or newer:

```
pip install "flet[all]==1.1.4" flet-camera==1.1.4 flet-audio==1.1.4 numpy pillow
flet run --web src/main.py
```

## Develop

```
pip install pytest ruff mypy
pytest
ruff check . && ruff format --check .
mypy
```

Every push to `main` runs these checks. If they pass, GitHub Actions publishes the web app to GitHub Pages and
the Android APK to the Releases page.

### A faster start on the web

Python has to be downloaded before the site can run. `tools/prepare_site.py` compresses its standard library, packs
the pure-Python packages together, starts Python while the interface is still loading, and shows a preview at once.

## Privacy and limits

The Android app and the published website process pictures on the device, and never store or send them. With
`flet run --web`, processing happens on the computer that runs the command. The app recognises expressions,
not feelings, and accuracy depends on light and angle.

## Credits

- Expression network weights: [fer](https://github.com/justinshenk/fer), MIT licence
- Face and eye cascades: [OpenCV](https://github.com/opencv/opencv)
- Font: Open Sans, SIL Open Font License
- Test photo: NASA, public domain

Full texts are in [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt).
