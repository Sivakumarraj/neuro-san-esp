"""Optional CPU tool-calling smoke test. Never uses credentials or remote services."""
import hashlib
import json
import os
import re
import threading
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

from esp.eval.ratelimit import reserve_attempt

DIGEST = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
_LOCK = threading.Lock()


@lru_cache(maxsize=1)
def _load():
    from llama_cpp import Llama

    path = Path(os.environ["ESP_QWEN_FILE"])
    with path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unrecognized Qwen checkpoint")
    return Llama(model_path=str(path), n_ctx=4096, n_threads=1, n_threads_batch=1,
                 seed=42, verbose=False)


def prompt_for(messages, tools):
    def clean(text):
        return str(text).replace("<|", "< |")

    parts = [clean(m.content) for m in messages if m.type == "system"]
    if tools:
        parts.append("You may call one of these functions:\n<tools>")
        parts.extend(json.dumps(t) for t in tools)
        parts.append('</tools>\nFor each function call, return a json object with function name '
                     'and arguments within <tool_call></tool_call> XML tags:\n'
                     '<tool_call>\n{"name": <function-name>, "arguments": <args-json-object>}'
                     '\n</tool_call>')
    prompt = "<|im_start|>system\n" + "\n".join(parts) + "<|im_end|>\n"
    for message in messages:
        if message.type == "system":
            continue
        role = "assistant" if isinstance(message, AIMessage) else "user"
        content = clean(message.content)
        if isinstance(message, ToolMessage):
            content = f"<tool_response>\n{content}\n</tool_response>"
        for call in getattr(message, "tool_calls", []):
            data = {"name": call["name"], "arguments": call["args"]}
            content += "<tool_call>\n" + clean(json.dumps(data)) + "\n</tool_call>"
        prompt += f"<|im_start|>{role}\n{content}<|im_end|>\n"
    return prompt + "<|im_start|>assistant\n"


def parse_calls(text, tools):
    names = {t["function"]["name"] for t in tools}
    calls = []
    for raw in re.findall(r"<tool_call>(.*?)</tool_call>", text, re.S):
        item = json.loads(raw)
        if item["name"] not in names or not isinstance(item["arguments"], dict):
            raise ValueError("Invalid tool request")
        calls.append(dict(name=item["name"], args=item["arguments"], id=uuid4().hex))
    if "<tool_call>" in text and not calls:
        raise ValueError("Truncated tool request")
    return calls


class LocalQwen(BaseChatModel):
    model_name: str = "Qwen2.5-0.5B-Instruct-Q4_K_M"

    @property
    def _llm_type(self):
        return "esp-local-qwen"

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(t) for t in tools])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        tools = kwargs.get("tools", [])
        prompt = prompt_for(messages, tools)
        with _LOCK:
            model = _load()
            reserve_attempt()
            response = model(prompt, max_tokens=96, temperature=0, stop=["<|im_end|>"])
        text = response["choices"][0]["text"].strip()
        calls = parse_calls(text, tools)
        usage = response["usage"]
        message = AIMessage(content="" if calls else text, tool_calls=calls,
                            usage_metadata={"input_tokens": usage["prompt_tokens"],
                                            "output_tokens": usage["completion_tokens"],
                                            "total_tokens": usage["total_tokens"]},
                            response_metadata={"model_name": self.model_name})
        return ChatResult(generations=[ChatGeneration(message=message)])
