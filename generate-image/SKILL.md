---
name: generate-image
description: Make a new image with Sonilo from a text description, or change and combine pictures the user already has, using models such as Seedream, FLUX 3 and GPT Image 2. Use when the user asks Sonilo for a picture, product shot, poster, thumbnail, or a first frame for a video. For a moving clip, use generate-video. Needs the hosted Sonilo MCP server. Each image is a paid call.
license: MIT
compatibility: "Requires the hosted Sonilo MCP server (https://api.sonilo.com/mcp, OAuth sign-in). The local sonilo-mcp server, the `sonilo` CLI and the SDKs do not have these tools. See the setup-api-key skill."
allowed-tools: Bash, Read, Write, mcp__sonilo__*, mcp__sonilo-hosted__*
---

# Sonilo Generate Image

Make one image from a description, or change and combine pictures. The image
usually comes back at once.

> **Setup:** See the [setup-api-key](../setup-api-key) skill, "Hosted server".

> ⚠️ **Cost:** every image is a paid call. Tell the user the model, and the price if you can see it, before the first one. Make one image per picture they asked for, and no extra versions. The $1 free credit for new accounts covers some image models, not all.

## Before you start

These tools are on the **hosted** server only. If `generate_image` is not among
the connected tools, say so and offer the [setup-api-key](../setup-api-key)
skill. Do not look for a `sonilo` command: the CLI and the local server do not
make images. Someone writing code can use the [HTTP API](#http-api) instead.

1. **Call `list_models(kind="image")`.** It is free and shows each model's
   `resolutions`, `ratios`, `max_images` and, in most apps, `price_usd`. Never
   use a model ID that is not in the list.
2. **Pick a model.** Use the one the user names. Otherwise take one that fits,
   and say which. To change or combine pictures, `max_images` must be at least
   the number of pictures; a model with `0` works from text only.
3. **Price:** `price_usd` is in US dollars for one image at each resolution
   (`per_image_1K`). `per_input_image`, where present, is added for each picture
   you pass in. ChatGPT and Codex get no prices: say that you cannot see them,
   and do not guess or search the web. If the user wants the cheapest there, name
   the models that fit and let them choose.

## Quick Start

```
list_models(kind="image")

generate_image(
    model="seedream-5.5",
    prompt="A glass perfume bottle on a white marble table, soft morning light",
    ratio="1:1"
)
```

Change a picture:

```
generate_image(
    model="seedream-5.5",
    prompt="Keep the bottle exactly as it is and replace the background with a pine forest",
    reference_image_urls=["https://example.com/bottle.png"]
)
```

## Tools

| Tool | Description |
|------|-------------|
| `list_models(kind?)` | Models this account can run, with their limits. Free. |
| `generate_image(model, prompt, resolution?, ratio?, reference_image_urls?)` | Make one image. Paid. |
| `get_model_result(task_id)` | The finished image, when the first call answered `processing`. Free. |

## Parameters

| Parameter | Type | Default | Notes |
|-----------|------|---------|-------|
| `model` | string | — | Required. An `id` from `list_models`. |
| `prompt` | string | — | Required. Up to 5,000 characters. |
| `resolution` | string | `1K` | One of the model's `resolutions`. |
| `ratio` | string | `1:1` | One of the model's `ratios`. |
| `reference_image_urls` | list[str] | — | Pictures to change or combine, in the order the prompt names them. Up to the model's `max_images`. |

**Pictures on the user's computer:** upload them with `create_upload_url`
(`.jpg`, `.jpeg`, `.png` or `.webp`; steps in
[preflight](../references/preflight.md), Step 4) and pass the `file_url`.

## Prompting

- Name the subject, the place, the light and the style. For text in the image,
  put the exact words in quotation marks.
- When changing a picture, say what must stay the same as well as what changes.
- Keep the user's own words. If you add detail, show the prompt you used.

## Getting the result

- On `succeeded`, save every file in `urls`. The links redirect, so use
  `curl -L`. If `message` says a link stops working, download it now.
- On `processing`, call `get_model_result(task_id)` after about 15 seconds. **Do
  not make the image again**: that is a second paid call.
- On `failed`, tell the user the reason in `message`. A failed image is not
  charged.

To turn the image into a clip, pass its URL to `generate_video` as
`first_frame_url`; see [generate-video](../generate-video). That is a separate
paid job.

## HTTP API

For code, the same models run over plain HTTP, with an API key:

```bash
curl -X POST "https://api.sonilo.com/v1/media/generate" \
  -H "Authorization: Bearer $SONILO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "seedream-5.5",
    "params": {"prompt": "A glass bottle on a marble table", "size": "1024x1024"}
  }'
# if status is pending: GET /v1/media/result?jobId=<id>
```

The fields in `params` are not the MCP parameters. See the
[image guide](https://platform.sonilo.com/docs/image). Download the file within
24 hours.

## Error Handling

| Error | What to do |
|---|---|
| The model refused the request | Nothing was charged. Tell the user, and change the prompt or pictures with them. |
| `insufficient_balance`, or the free credit does not cover this model | Nothing was charged. Adding money at https://platform.sonilo.com/dashboard/billing fixes it. |
| Daily limit for running models over MCP | Try again tomorrow (UTC), or use the HTTP API. |
| A resolution, ratio or picture-count error | Fix the value using the model's entry in `list_models`. Nothing was charged. |
