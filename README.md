# Agilent MSO6034A Automation

Python SCPI automation, deep-memory waveform capture, PNG screenshot retrieval, and software protocol decoding for the **Agilent MSO6034A / DSO6034A** mixed-signal oscilloscope over LAN (port `5025`).

## Installation

```bash
pip install -r requirements.txt
pip install --no-build-isolation --no-deps -e .
```

## Quickstart

```bash
# Query oscilloscope status
python -m mso6034a --profile profiles/ez80f91_sdio.json status

# Capture PNG screenshot
python -m mso6034a --profile profiles/ez80f91_sdio.json screenshot -o screen.png

# Decode 1-bit SD commands from live POD1 memory
python -m mso6034a --profile profiles/ez80f91_sdio.json decode-sd --live --mode RAW
```

## Testing

```bash
pytest -v
```
