# What Kitchen Table OS builds on

Kitchen Table's own code is under the MIT license. The parts below are downloaded when you build it or switch on voice; none of them are in this
repository. Checked in December 2026.

## Voice models (downloaded when you switch on voice)

| Model | For | License |
|---|---|---|
| [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M), as packed by [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | Speaking | Apache 2.0. Part of its training audio is CC BY: Koniwa (CC BY 3.0) and SIWIS (CC BY 4.0) |
| [Whisper base.en](https://huggingface.co/Systran/faster-whisper-base.en) by OpenAI, converted by Systran | Listening | MIT |

"Sterling" is a mix of three of Kokoro's own British voices. No voice imitates a particular person.

## Main packages

| Package | License |
|---|---|
| anthropic, openai, tzdata | Apache 2.0 |
| pyjwt, fastapi, faster-whisper, ctranslate2, onnxruntime, kokoro-onnx | MIT |
| httpx2, uvicorn, websockets, numpy, icalendar | BSD |
| recurring-ical-events | LGPL 3 or later |
| pywebpush, py-vapid | MPL 2.0 |
| **phonemizer and eSpeak NG** (pronunciation, used by Kokoro) | **GPL 3 or later** |

If you publish a ready-made Docker image, it contains the GPL and LGPL parts, so the image has to follow their terms as well: include
the license texts and say where the source is. Sharing this repository does not need that.
