# punched-media-format-tooling

Python tools for the [Punched Media Format](https://github.com/tjdavey/punched-media-format)
(PMF). They need Python 3 and have no other dependencies.

`check.py` has two functions:

- `check(data)` checks the bytes of a `.pmf` file against the specification. It
  returns the punched positions as cards of frames, or raises `ValueError`. It is
  stricter than a normal reader, because it also rejects metadata values that do
  not match their type.
- `listing_bytes(text)` converts an annotated hex listing to bytes.

## Tests

```
python3 -m unittest -v
```

Some tests use the example files in the specification repository. By default they
are read from a `punched-media-format` folder next to this one. To use another
location, set `PMF_EXAMPLES` to the path of the `examples` folder. If the files are
not found, those tests are skipped.

## Licence

Copyright 2026 Tristan Davey. Licensed under the [MIT licence](LICENSE).
