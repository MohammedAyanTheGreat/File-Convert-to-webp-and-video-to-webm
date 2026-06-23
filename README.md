# Converter V3

Converter V3 is a simple Windows desktop tool for converting images to WEBP and videos to WEBM. It includes batch conversion, resize options for images, live video progress, overall batch progress, and a clean cancel-on-close behavior so conversion tasks stop when the app closes.

## Features

- Convert common image formats to `.webp`
- Convert common video formats to `.webm`
- Batch convert selected files or an entire folder
- Resize images with optional aspect-ratio lock
- Choose WEBP quality
- Choose video output size/quality presets
- Choose video resolution
- Live FFmpeg progress for videos
- Stops active conversion work when the app is closed
- PyInstaller spec for building a single Windows `.exe`

## Requirements

- Windows
- Python 3
- Pillow
- FFmpeg

The app first looks for bundled FFmpeg inside a PyInstaller build. When running from source, it looks for:

```text
C:\ffmpeg\bin\ffmpeg.exe
```

If FFmpeg is available in your system `PATH`, the app can use that too.

## Run From Source

Using Anaconda Prompt:

```bat
cd "C:\Users\user\OneDrive - Manipal Education (MENA) FZ LLC\Documents\Python Projects\Image Converter"
conda install pillow
python converter_v3.py
```

Or with pip:

```bat
pip install -r requirements.txt
python converter_v3.py
```

## Build One EXE

The included `converter_v3_onefile.spec` bundles this local FFmpeg file:

```text
C:\ffmpeg\bin\ffmpeg.exe
```

Install PyInstaller in Anaconda:

```bat
conda install -c conda-forge pyinstaller
```

Then build:

```bat
pyinstaller --clean --noconfirm converter_v3_onefile.spec
```

The output will be:

```text
dist\ConverterV3.exe
```

You can also run:

```bat
build_converter_v3.bat
```

## Notes

- If your FFmpeg is installed somewhere else, update `converter_v3_onefile.spec`.
- Very compressed source videos may not always become smaller after conversion. Use the `Tiny` or `Smaller` video size preset for stronger compression.
- Converted files are written to a `converted` folder next to the original files.

## License

MIT License
