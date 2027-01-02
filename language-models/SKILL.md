---
name: language-models
description: Use large language models through Sonilo - Kimi, DeepSeek, GLM, Qwen, MiniMax, Hy and GPT - with one API key and balance. Use when the user asks Sonilo or a named other model a question ("ask Kimi to review this", "what does DeepSeek say"), or wants to call a language model from their own code, or run Claude Code or Codex on one, through the Sonilo API. Not for ordinary questions the assistant can answer itself. Each call is paid per token.
license: MIT
compatibility: "Asking a model in chat requires the hosted Sonilo MCP server (https://api.sonilo.com/mcp, OAuth sign-in). Calling one from code requires SONILO_API_KEY. The local sonilo-mcp server, the `sonilo` CLI and the Sonilo SDKs do not have language models. See the setup-api-key skill."
allowed-tools: Bash, Read, Write, mcp__sonilo__*
---

# Sonilo Language Models

Two different jobs. Pick by what the user wants:

| The user wants | Go to |
|---|---|
| An answer from another model, here in the conversation | [Ask a model](#ask-a-model) |
| A language model in their own app or script | [Call it from code](#call-it-from-code) |
| Claude Code or Codex to run on one of these models | [Coding agents](#coding-agents) |

> **Setup:** See the [setup-api-key](../setup-api-key) skill. Asking a model needs the "Hosted server" path; code needs an API key.

> ⚠️ **Cost:** every call is billed per token, input and output, and thinking counts as output. Answer ordinary questions yourself. Call another model only when the user asks for one. The $1 free credit for new accounts covers some language models, not all.

## Ask a model

These tools are on the **hosted** server only. If `chat` is not among the
connected tools, say so and offer the [setup-api-key](../setup-api-key) skill.

1. **Call `list_models(kind="language")`.** It is free and shows each model's
   `id`, `context_tokens`, `max_output_tokens`, `takes_images`,
   `reasoning_efforts` and, in most apps, `price_usd` in US dollars per million
   tokens. Never use a model ID that is not in the list.
2. **Use the model the user names.** If they name only a maker ("ask Kimi") and
   the list has several of its models, take the first and say which one. If they
   name none, offer two or three that fit and let them choose.
3. **Send everything the model needs.** It sees only this call: not the
   conversation, not the user's files. Put the code or text in `prompt`.
   Leave out passwords, keys and anything private the question does not need.

```
list_models(kind="language")

chat(
    model="kimi-k3.1-pro",
    prompt="Review this function for bugs. Be brief.\n\n<the code>"
)
# -> {"status": "succeeded", "text": "...", "cut_off": false, ...}
```

A long answer comes back as `processing` with a `task_id`. Fetch it with
`get_model_result(task_id)` after about 20 seconds. **Do not ask again**: the
first answer is already being charged. It is kept for 24 hours.

Show the answer as that model's answer, with its name. Your own view, if you
add one, comes separately.

### Tools

| Tool | Description |
|------|-------------|
| `list_models(kind?)` | Models this account can run, with their limits. Free. |
| `chat(model, prompt, system?, image_urls?, max_tokens?, reasoning_effort?)` | One question, one answer. Paid. |
| `get_model_result(task_id)` | The answer, when `chat` came back with `processing`. Free. |

### Parameters

| Parameter | Type | Default | Notes |
|-----------|------|---------|-------|
| `model` | string | — | Required. An `id` from `list_models`. |
| `prompt` | string | — | Required. Up to 400,000 characters together with `system`. |
| `system` | string | — | Instructions for the model. |
| `image_urls` | list[str] | — | Pictures for the model to look at, only when `takes_images` is true. Upload a local picture with `create_upload_url` (steps in [preflight](../references/preflight.md), Step 4). |
| `max_tokens` | integer | `32768` | The most the answer may use, thinking included. Lower it to limit the cost. |
| `reasoning_effort` | string | the model's own | One of the model's `reasoning_efforts`. Lower is faster and cheaper. |

If `cut_off` is true, the answer stopped at `max_tokens`. If `text` is empty as
well, the model spent everything on thinking: raise `max_tokens` or lower
`reasoning_effort`, and tell the user before paying for another try.

**GPT models are not in this tool.** They run over the API only; see below.

**No follow-up memory.** Each call starts fresh. For a second question, put the
earlier question and answer into `prompt`.

## Call it from code

The API takes the OpenAI format, so an OpenAI SDK works. Change the base URL,
the key and the model ID. There is no Sonilo SDK call for this.

```python
import os
from openai import OpenAI

client = OpenAI(
    base_url="https://api.sonilo.com/v1",
    api_key=os.environ["SONILO_API_KEY"],
)
response = client.chat.completions.create(
    model="kimi-k3.1-pro",
    messages=[{"role": "user", "content": "Hello"}],
)
print(response.choices[0].message.content)
```

```ts
import OpenAI from "openai";

const client = new OpenAI({
  baseURL: "https://api.sonilo.com/v1",
  apiKey: process.env.SONILO_API_KEY,
});
const response = await client.chat.completions.create({
  model: "kimi-k3.1-pro",
  messages: [{ role: "user", content: "Hello" }],
});
console.log(response.choices[0].message.content);
```

```bash
curl "https://api.sonilo.com/v1/chat/completions" \
  -H "Authorization: Bearer $SONILO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "kimi-k3.1-pro", "messages": [{"role": "user", "content": "Hello"}]}'
```

`GET https://api.sonilo.com/v1/models` lists the model IDs, limits and prices.
Do not guess an ID.

| Format | Endpoint | Use it for |
|---|---|---|
| Chat completions | `POST /v1/chat/completions` | New code. Every model except GPT. |
| Responses | `POST /v1/responses` | **GPT models, only here**, with `stream: true`. Nothing is stored, so send the whole conversation each time. |
| Messages | `POST /v1/messages` | Tools that speak only Anthropic's format. The base URL has no `/v1`. Not GPT. |

Streaming, tool calls, JSON output and pictures depend on the model. Read the
guide before writing that code:
[language models](https://platform.sonilo.com/docs/chat),
[GPT models](https://platform.sonilo.com/docs/gpt),
[tool calls](https://platform.sonilo.com/docs/tool-calling),
[JSON output](https://platform.sonilo.com/docs/json-output),
[pictures](https://platform.sonilo.com/docs/image-input),
[thinking levels](https://platform.sonilo.com/docs/reasoning-effort).

## Coding agents

Claude Code and Codex can run on these models with a Sonilo API key. The
settings are in
[Coding agents](https://platform.sonilo.com/docs/chat#coding-agents), and for
Codex with a GPT model in [GPT models](https://platform.sonilo.com/docs/gpt).
This changes which model the user's agent runs on and bills their Sonilo
balance, so show them the change and let them confirm before you edit a config
file.

## Error Handling

| Error | What to do |
|---|---|
| Unknown model | Use an ID from `list_models` or `GET /v1/models`. |
| `insufficient_balance`, or the free credit does not cover this model | Adding money at https://platform.sonilo.com/dashboard/billing fixes it. The highest possible cost is held first, so a lower `max_tokens` can also help when the balance is low. |
| Daily limit for running models over MCP | Try again tomorrow (UTC), or use the API. |
| `400` from the API | The message names the value that was refused. Not every model takes every option. |
| `429` | Wait a full minute, then try again. |
| The model could not answer | Nothing was charged. Try once more or offer another model. |
