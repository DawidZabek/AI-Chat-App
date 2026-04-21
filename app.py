from flask import Flask, render_template, request, Response, stream_with_context
from dotenv import load_dotenv
from google import genai
from google.genai import types
import os
import time
import json

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/models")
def list_models():
    try:
        models = []
        for m in client.models.list():
            short = m.name.split("/")[-1]
            actions = getattr(m, "supported_actions", []) or []
            if "generateContent" not in actions:
                continue
            if not short.startswith("gemini"):
                continue
            models.append(short)
        models.sort()
        return {"models": models}
    except Exception as e:
        return {"models": [], "error": str(e)}


@app.route("/chat", methods=["POST"])
def chat():
    def generate():
        logs = []
        start_time = time.time()

        def log(msg):
            logs.append(msg)
            yield f"data: {json.dumps({'type': 'log', 'content': msg})}\n\n"

        try:
            model_name = request.form.get("model", "gemini-2.0-flash")
            system_prompt = request.form.get("system_prompt", "").strip()
            message = request.form.get("message", "").strip()
            history_json = request.form.get("history", "[]")
            web_search = request.form.get("web_search", "false").lower() == "true"

            yield from log(f"[{time.strftime('%H:%M:%S')}] Request received")
            yield from log(f"[{time.strftime('%H:%M:%S')}] Model: {model_name}")

            if web_search:
                yield from log(f"[{time.strftime('%H:%M:%S')}] Web search: enabled")

            if not message and not request.files.getlist("files[]"):
                yield f"data: {json.dumps({'type': 'error', 'content': 'Empty message'})}\n\n"
                return

            try:
                history = json.loads(history_json)
            except Exception:
                history = []

            # Build conversation history contents
            contents = []
            for turn in history:
                role = turn.get("role", "user")
                text = turn.get("text", "")
                if text:
                    contents.append(
                        types.Content(role=role, parts=[types.Part(text=text)])
                    )

            # Build current user turn parts
            current_parts = []

            # Process file attachments
            files = request.files.getlist("files[]")
            if files and any(f.filename for f in files):
                valid_files = [f for f in files if f.filename]
                yield from log(f"[{time.strftime('%H:%M:%S')}] Processing {len(valid_files)} file(s)")
                for f in valid_files:
                    file_bytes = f.read()
                    mime_type = f.content_type or "application/octet-stream"
                    size_kb = round(len(file_bytes) / 1024, 1)
                    yield from log(
                        f"[{time.strftime('%H:%M:%S')}] File: {f.filename} "
                        f"({mime_type}, {size_kb} KB)"
                    )
                    current_parts.append(
                        types.Part(
                            inline_data=types.Blob(data=file_bytes, mime_type=mime_type)
                        )
                    )

            if message:
                current_parts.append(types.Part(text=message))

            if not current_parts:
                yield f"data: {json.dumps({'type': 'error', 'content': 'Nothing to send'})}\n\n"
                return

            contents.append(types.Content(role="user", parts=current_parts))

            # Build config
            config_kwargs = {}
            if system_prompt:
                config_kwargs["system_instruction"] = system_prompt
            if web_search:
                config_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

            config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None

            yield from log(f"[{time.strftime('%H:%M:%S')}] Sending to Gemini API...")

            # Stream the response
            generate_kwargs = {"model": model_name, "contents": contents}
            if config:
                generate_kwargs["config"] = config

            last_chunk = None
            for chunk in client.models.generate_content_stream(**generate_kwargs):
                if chunk.text:
                    yield f"data: {json.dumps({'type': 'chunk', 'content': chunk.text})}\n\n"
                last_chunk = chunk

            elapsed = round(time.time() - start_time, 2)
            yield from log(f"[{time.strftime('%H:%M:%S')}] Response complete in {elapsed}s")

            # Stats from final chunk
            stats = {}
            if last_chunk and getattr(last_chunk, "usage_metadata", None):
                um = last_chunk.usage_metadata
                stats = {
                    "prompt_tokens": getattr(um, "prompt_token_count", 0) or 0,
                    "output_tokens": getattr(um, "candidates_token_count", 0) or 0,
                    "total_tokens": getattr(um, "total_token_count", 0) or 0,
                    "elapsed_time": elapsed,
                }
                yield from log(
                    f"[{time.strftime('%H:%M:%S')}] Tokens — "
                    f"prompt: {stats['prompt_tokens']}, "
                    f"output: {stats['output_tokens']}, "
                    f"total: {stats['total_tokens']}"
                )
            else:
                stats = {"elapsed_time": elapsed}

            # Sources / grounding from final chunk
            sources = []
            try:
                if last_chunk and last_chunk.candidates:
                    gm = getattr(last_chunk.candidates[0], "grounding_metadata", None)
                    if gm:
                        for gc in (getattr(gm, "grounding_chunks", []) or []):
                            web = getattr(gc, "web", None)
                            if web:
                                sources.append({
                                    "title": getattr(web, "title", "") or "",
                                    "uri": getattr(web, "uri", "") or "",
                                })
                        if sources:
                            yield from log(
                                f"[{time.strftime('%H:%M:%S')}] Found {len(sources)} source(s)"
                            )
            except Exception as src_err:
                yield from log(f"[{time.strftime('%H:%M:%S')}] Sources: {src_err}")

            yield f"data: {json.dumps({'type': 'done', 'stats': stats, 'sources': sources})}\n\n"

        except Exception as e:
            ts = time.strftime("%H:%M:%S")
            raw = str(e)
            # Try to produce a human-friendly message for common API errors
            friendly = raw
            retry_seconds = None
            try:
                import re
                if "429" in raw or "RESOURCE_EXHAUSTED" in raw:
                    m = re.search(r"Please retry in ([\d.]+)s", raw)
                    retry_seconds = int(float(m.group(1))) if m else None
                    models_hit = list(dict.fromkeys(re.findall(r"'model': '([^']+)'", raw)))
                    friendly = (
                        f"Quota exhausted for {', '.join(models_hit) or 'this model'}. "
                        + (f"Retry in {retry_seconds}s. " if retry_seconds else "")
                        + "Switch to a different model in the sidebar."
                    )
                elif "404" in raw or "NOT_FOUND" in raw:
                    friendly = f"Model not found. Pick a different one from the dropdown. ({raw[:120]})"
            except Exception:
                pass
            yield f"data: {json.dumps({'type': 'log', 'content': f'[{ts}] ERROR: {raw[:200]}'})}\n\n"
            payload = {"type": "error", "content": friendly}
            if retry_seconds:
                payload["retry_seconds"] = retry_seconds
            yield f"data: {json.dumps(payload)}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    app.run(debug=True)
