"""الاتصال بمزودي النماذج — واجهة OpenAI-compatible واحدة للجميع.

المفتاح يأتي من إعداد المستخدم ويُرسل للمزود الذي اختاره فقط.
لا يُطبع ولا يُسجَّل في أي مكان.
"""
import json
import urllib.error
import urllib.request

PROVIDERS = {
    "groq": {
        "name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
        "hint": "مفتاح من console.groq.com",
    },
    "openrouter": {
        "name": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "openai/gpt-4o-mini",
        "hint": "مفتاح من openrouter.ai/keys",
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "hint": "مفتاح من platform.openai.com",
    },
    "gemini": {
        "name": "Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "default_model": "gemini-2.0-flash",
        "hint": "مفتاح من aistudio.google.com",
    },
    "custom": {
        "name": "مخصص (OpenAI-compatible)",
        "base_url": "",
        "default_model": "",
        "hint": "أي خدمة بواجهة OpenAI: رابط أساسي + مفتاح + اسم نموذج",
    },
}


class LLMError(RuntimeError):
    pass


def chat(cfg: dict, messages, max_tokens: int = 2000, temperature: float = 0.4) -> str:
    base = (cfg.get("base_url") or "").rstrip("/")
    if not base:
        raise LLMError("الرابط الأساسي للمزود غير مضبوط. شغّل: office setup")
    url = base + "/chat/completions"
    body = json.dumps({
        "model": cfg.get("model") or "",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + (cfg.get("api_key") or ""))
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        if e.code in (401, 403):
            raise LLMError("المزود رفض المفتاح (401/403). تأكد من المفتاح ثم: office setup")
        raise LLMError(f"خطأ من المزود HTTP {e.code}: {detail}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LLMError(f"تعذّر الاتصال بالمزود: {e}")
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise LLMError("رد غير متوقع من المزود.")


def verify_key(cfg: dict) -> str:
    """طلب تجريبي صغير للتحقق من المفتاح والنموذج."""
    return chat(cfg, [{"role": "user", "content": "رد بكلمة واحدة: جاهز"}],
                max_tokens=16, temperature=0)
