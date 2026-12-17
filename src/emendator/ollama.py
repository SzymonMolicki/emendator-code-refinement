"""Small, non-streaming client for a loopback Ollama server."""

import json
import os
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit

from dotenv import dotenv_values

from . import EmendatorError
from .diagnostics import Diagnostics
from .tokens import count_tokens, reply_limit

DEFAULT_CONTEXT_SIZE = 16384
MIN_CONTEXT_SIZE = 4096
MAX_CONTEXT_SIZE = 32768
MAX_RESPONSE_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class Settings:
    host: tuple[str, int]
    context_size: int


def load_settings() -> Settings:
    values = dotenv_values(".env", interpolate=False)
    address = os.environ.get("OLLAMA_HOST", values.get("OLLAMA_HOST"))
    if not address:
        raise EmendatorError("Set OLLAMA_HOST in .env (see .env.example).")
    url = urlsplit(address)
    if (
        url.scheme != "http"
        or url.hostname not in {"127.0.0.1", "localhost", "::1"}
        or not url.port
        or url.username is not None
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise EmendatorError("OLLAMA_HOST must be a loopback HTTP address with a port.")
    raw_size = os.environ.get(
        "EMENDATOR_CONTEXT_SIZE",
        values.get("EMENDATOR_CONTEXT_SIZE", str(DEFAULT_CONTEXT_SIZE)),
    )
    size = 0
    if raw_size and raw_size.isascii() and raw_size.isdecimal():
        digits = raw_size.lstrip("0")
        if digits and len(digits) <= len(str(MAX_CONTEXT_SIZE)):
            size = int(digits)
    if not MIN_CONTEXT_SIZE <= size <= MAX_CONTEXT_SIZE:
        raise EmendatorError(
            "EMENDATOR_CONTEXT_SIZE must be an integer between "
            f"{MIN_CONTEXT_SIZE} and {MAX_CONTEXT_SIZE}."
        )
    host = ("::1" if url.hostname == "::1" else "127.0.0.1", url.port)
    return Settings(host, size)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    """Reject ambiguous objects without exposing model-controlled keys."""
    data = dict(pairs)
    if len(data) != len(pairs):
        raise EmendatorError("Duplicate key in JSON response.")
    return data


def _post(host: tuple[str, int], payload: dict) -> dict:
    connection = HTTPConnection(*host, timeout=120)
    try:
        connection.request(
            "POST",
            "/api/chat",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise EmendatorError(
                f"Ollama HTTP {response.status}. Check the server and model tag."
            )
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise EmendatorError("Ollama response exceeds the 8 MiB read limit.")
        return json.loads(raw, object_pairs_hook=_unique_object)
    except (OSError, HTTPException) as exc:
        raise EmendatorError(
            f"Cannot reach Ollama at {host[0]}:{host[1]}: {exc}"
        ) from exc
    except ValueError as exc:
        raise EmendatorError("Ollama returned invalid JSON.") from exc
    finally:
        connection.close()


def chat(
    settings: Settings,
    rules: str,
    diagnostics: Diagnostics,
    step: str,
    model: str,
    task: str,
    data: dict,
    fields: dict,
    *,
    code: bool = False,
) -> dict:
    system = f"{rules}\n\n{task}"
    user = json.dumps(data, ensure_ascii=False)
    limit = reply_limit(
        model,
        settings.context_size,
        system,
        user,
        source=data["source"] if code else None,
        changes=len(data["changes"]) if code or step == "plan" else 1,
    )
    schema = {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }
    call = diagnostics.start(step, model)
    reply = _post(
        settings.host,
        {
            "model": model,
            "stream": False,
            "truncate": False,
            "shift": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "options": {
                "temperature": 0,
                "num_ctx": settings.context_size,
                "num_predict": limit,
            },
        },
    )
    call.measure(reply, settings.context_size)
    if (
        not isinstance(reply, dict)
        or reply.get("done") is not True
        or reply.get("done_reason") != "stop"
    ):
        raise EmendatorError(
            f"Incomplete response from {model}. Check the context limit."
        )
    try:
        text = reply["message"]["content"]
        content = json.loads(text, object_pairs_hook=_unique_object)
    except (KeyError, TypeError, ValueError) as exc:
        raise EmendatorError(f"Invalid structured response from {model}.") from exc
    prompt_tokens = reply.get("prompt_eval_count", 0)
    generated = reply.get("eval_count", 0)
    if any(type(n) is not int or n < 0 for n in (prompt_tokens, generated)):
        raise EmendatorError(f"Invalid token counts from {model}.")
    output_tokens = max(generated, count_tokens(model, text))
    if output_tokens > limit or prompt_tokens + output_tokens > settings.context_size:
        raise EmendatorError(f"{model} exceeded the token budget. No changes written.")
    if not isinstance(content, dict) or content.keys() != fields.keys():
        raise EmendatorError(f"Unexpected response fields from {model}.")
    for key, spec in fields.items():
        value = content[key]
        if spec["type"] == "array":
            if not isinstance(value, list) or len(value) > spec["maxItems"]:
                raise EmendatorError(f"Invalid {key} from {model}.")
            values, spec = value, spec["items"]
        else:
            values = [value]
        if any(
            not isinstance(item, str)
            or ("enum" in spec and item not in spec["enum"])
            or ("maxLength" in spec and len(item) > spec["maxLength"])
            for item in values
        ):
            raise EmendatorError(f"Invalid {key} from {model}.")
    return content
