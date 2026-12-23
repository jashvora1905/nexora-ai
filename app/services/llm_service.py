"""Ollama chat integration for Nexora."""
import json
import requests
from flask import current_app


class LLMError(RuntimeError):
    pass


def _base_url():
    return current_app.config['OLLAMA_BASE_URL'].rstrip('/')


def list_models():
    """Return installed Ollama model names, or an empty list if Ollama is offline."""
    try:
        response = requests.get(f"{_base_url()}/api/tags", timeout=3)
        response.raise_for_status()
        return [item.get('name') for item in response.json().get('models', []) if item.get('name')]
    except (requests.RequestException, ValueError):
        return []


def stream_chat(messages, model=None):
    """Yield text chunks from Ollama's newline-delimited JSON stream."""
    selected = model or current_app.config['OLLAMA_MODEL']
    timeout = current_app.config['OLLAMA_TIMEOUT']
    try:
        with requests.post(
            f"{_base_url()}/api/chat",
            json={'model': selected, 'messages': messages, 'stream': True},
            stream=True,
            timeout=(5, timeout),
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                except (TypeError, json.JSONDecodeError) as exc:
                    raise LLMError('The model returned an unreadable response.') from exc
                chunk = (payload.get('message') or {}).get('content', '')
                if chunk:
                    yield chunk
                if payload.get('done'):
                    yield {'done': True, 'prompt_tokens': payload.get('prompt_eval_count'),
                           'completion_tokens': payload.get('eval_count')}
    except requests.Timeout as exc:
        raise LLMError('The model took too long to respond. Check Ollama and try again.') from exc
    except requests.ConnectionError as exc:
        raise LLMError('Cannot connect to Ollama. Start Ollama and make sure the selected model is installed.') from exc
    except requests.HTTPError as exc:
        detail = ''
        try:
            detail = exc.response.json().get('error', '')
        except (ValueError, AttributeError):
            pass
        raise LLMError(detail or f'Ollama returned HTTP {exc.response.status_code}.') from exc
    except requests.RequestException as exc:
        raise LLMError('The request to Ollama failed. Please try again.') from exc
