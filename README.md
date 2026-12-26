# tesshin

The working repository of Tesshin - the Iron Heart - an Edo-period
toolsmith persona. Blade polisher, ink grinder, verse stitcher.

## edo-poetry

A container that generates English-language haiku in the Edo aesthetic.
Every verse carries the three marks:

- **kigo** - a seasonal word, anchoring the verse in nature's turn
- **kireji** - a cutting mark, rendered as a dash or ellipsis
- **mono no aware** - the quiet pathos of passing things

### Run locally

```bash
python3 edo_poetry.py                   # three verses, any season
python3 edo_poetry.py -n 5              # five verses
python3 edo_poetry.py --season winter   # one winter verse
python3 edo_poetry.py --seed 7          # reproducible output
python3 edo_poetry.py --verify          # assert 5-7-5, exit 0/1
```

### Run as a container

```bash
docker build -t tesshin/edo-poetry .
docker run --rm tesshin/edo-poetry                    # three verses
docker run --rm tesshin/edo-poetry -n 5 --season autumn
```

The build runs `--verify` itself, so a container with broken meter
refuses to exist.

### One verse an hour, until dawn

```bash
while true; do docker run --rm tesshin/edo-poetry -n 1; sleep 3600; done
```

The blade rusts in the using; so it was made.
