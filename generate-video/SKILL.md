---
name: generate-video
description: Make a new video with Sonilo from a text description, a starting picture, or reference pictures, using models such as Seedance and MiniMax H3. Use when the user asks for a video that does not exist yet, or wants a photo or product picture turned into a moving clip. Not for adding sound to a video the user already has - for that use video-to-music, video-to-sfx or video-to-sound. Needs the hosted Sonilo MCP server. Each video is a paid job, so confirm the model and length first.
license: MIT
compatibility: "Requires the hosted Sonilo MCP server (https://api.sonilo.com/mcp, OAuth sign-in). The local sonilo-mcp server, the `sonilo` CLI and the SDKs do not have these tools. See the setup-api-key skill."
allowed-tools: Bash, Read, Write, mcp__sonilo__*, mcp__sonilo-hosted__*
---

# Sonilo Generate Video

Make a video from a description, from a first frame, or from reference
pictures. The job runs in the background and usually takes one to five minutes.

> **Setup:** See the [setup-api-key](../setup-api-key) skill, "Hosted server".

> ⚠️ **Cost:** one video can cost from a few cents to several dollars, depending on the model, length and resolution. Before every video, tell the user the model, the length and the cost if you can see it, and get a yes. Make one at a time, and never add extra versions. The $1 free credit for new accounts does not cover video.

> **Already have a video that needs sound?** Use [video-to-music](../video-to-music), [video-to-sfx](../video-to-sfx) or [video-to-sound](../video-to-sound). This skill makes new pictures; it does not edit or score an existing video.

## Before you start

These tools are on the **hosted** server only. If `generate_video` is not among
the connected tools, say so and offer the [setup-api-key](../setup-api-key)
skill. Do not look for a `sonilo` command: the CLI and the local server do not
make videos. Someone writing code can use the [HTTP API](#http-api) instead.

1. **Call `list_models(kind="video")`.** It is free and shows what this account
   can run now: each model's `resolutions`, `ratios`, `seconds` (shortest and
   longest), `max_images` and, in most apps, `price_usd`. Never use a model ID
   that is not in the list.
2. **Pick a model.** Use the one the user names. Otherwise take one that fits
   the length, resolution and number of pictures, and say which one and why.
3. **Say what it will cost and get a yes.** `price_usd` is in US dollars for a
   5-second video at each resolution (`5_seconds_720p`), so 10 seconds is about
   double. ChatGPT and Codex get no prices: say that you cannot see them, and do
   not guess or search the web. If the user wants the cheapest there, name the
   models that fit and let them choose.

A model the user asks for may be missing from the list. Some run only over the
HTTP API, which needs an API key; the
[video guide](https://platform.sonilo.com/docs/video) has them all. Offer that
or a model from the list. If it is in neither, Sonilo does not have it. Do not switch without asking.

## Quick Start

```
list_models(kind="video")

generate_video(
    model="seedance-2.0-fast",
    prompt="A red fox runs through fresh snow at sunrise, camera following low and close",
    seconds=5
)
# -> {"task_id": "...", "status": "processing", ...}

get_model_result(task_id="...")   # about every 15 seconds
```

Start from a picture:

```
generate_video(
    model="seedance-2.0-fast",
    prompt="The bottle turns slowly as light moves across the glass",
    first_frame_url="https://example.com/bottle.png"
)
```

## Tools

| Tool | Description |
|------|-------------|
| `list_models(kind?)` | Models this account can run, with their limits. Free. |
| `generate_video(model, prompt?, seconds?, resolution?, ratio?, first_frame_url?, last_frame_url?, reference_image_urls?, sound?)` | Start one video. Paid. |
| `get_model_result(task_id)` | Progress or the finished video. Free. |

## Parameters

| Parameter | Type | Default | Notes |
|-----------|------|---------|-------|
| `model` | string | — | Required. An `id` from `list_models`. |
| `prompt` | string | — | Up to 5,000 characters. Seedance models can work from a picture alone; the others always need a prompt. |
| `seconds` | integer | `5` | Must be inside the model's `seconds` range. |
| `resolution` | string | `720p` (`768P` on MiniMax) | One of the model's `resolutions`. Higher costs more. |
| `ratio` | string | `16:9` | One of the model's `ratios`. A video that starts from a picture keeps that picture's shape. |
| `first_frame_url` | string | — | The video starts from this picture. |
| `last_frame_url` | string | — | The video ends on this picture. Needs `first_frame_url`. |
| `reference_image_urls` | list[str] | — | Pictures of a person, product or style to keep. Up to the model's `max_images`. Cannot be combined with `first_frame_url`. |
| `sound` | bool | `true` | `false` makes a silent video. |

**First frame or reference?** Use `first_frame_url` when the video should open
on exactly this picture, such as a product photo that starts to move. Use
`reference_image_urls` when the same product or person should appear in a new
scene.

**Pictures on the user's computer:** upload them with `create_upload_url`
(`.jpg`, `.jpeg`, `.png` or `.webp`; steps in
[preflight](../references/preflight.md), Step 4) and pass the `file_url`.

## Prompting

- Say what moves, how the camera moves, and what the light and place are like.
  One clear action fits in 5 seconds; a story with four beats does not.
- With a starting picture, describe the movement, not the picture. If the user
  gives no direction, ask for gentle movement and add no people, text or events.
- Keep the user's own words. If you add detail, show the prompt you used.

## Getting the result

- Fetch it with `get_model_result`. `get_generation_task` (`get_sfx_task` on
  the local server) is for music, sound effects, dubbing and subtitles, and
  does not know these tasks.
- While `status` is `processing`, wait about 15 seconds and check again. **Do
  not start the video again**: that is a second paid job.
- On `succeeded`, save every file in `urls`. The links redirect, so use
  `curl -L`. If `message` says a link stops working, download it now.
- On `failed`, tell the user the reason in `message`. A failed video is not
  charged. Change the prompt only with the user's agreement.

## Adding Sonilo music or sound effects

When the user wants a new video **with** Sonilo music or effects:

1. Call `generate_video` with `sound=false`.
2. Wait until it has succeeded.
3. Pass its URL as `video_url` to `video_to_video_music`, `video_to_video_sfx`
   or `video_to_video_sound`, which return the video with the sound in it.

Step 3 is a second charge, so do it only when the user asked for that sound. If
it fails, deliver the silent video and say what is missing.

## HTTP API

For code, the same models run over plain HTTP, with an API key:

```bash
curl -X POST "https://api.sonilo.com/v1/media/generate" \
  -H "Authorization: Bearer $SONILO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "seedance-2.0-fast",
    "params": {
      "content": [{"type": "text", "text": "A red fox runs through fresh snow"}],
      "duration": 5,
      "resolution": "720p",
      "ratio": "16:9"
    }
  }'
# -> {"id": "...", "status": "pending", ...}

curl "https://api.sonilo.com/v1/media/result?jobId=<id>" \
  -H "Authorization: Bearer $SONILO_API_KEY"
# repeat about every 10 seconds until status is completed or failed
```

The fields in `params` are not the MCP parameters and differ by model. Read the
[video guide](https://platform.sonilo.com/docs/video) before writing code.
Download the file within 24 hours.

## Error Handling

| Error | What to do |
|---|---|
| The model refused the request | Nothing was charged. Tell the user, and change the prompt or pictures with them. |
| `insufficient_balance`, or the free credit does not cover it | Nothing was charged. Adding money at https://platform.sonilo.com/dashboard/billing fixes it. |
| Daily limit for running models over MCP | Try again tomorrow (UTC), or use the HTTP API. |
| This model is not available right now | Call `list_models` again and offer another model. |
| A length, resolution, ratio or picture-count error | Fix the value using the model's entry in `list_models`. Nothing was charged. |
