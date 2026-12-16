"""A text-only LangChain adapter for the optional, local Neuro-SAN reader."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from apps.web.local_model import _model, folder


class MeridianT5(BaseChatModel):
    model_name: str = "google/flan-t5-small"

    @property
    def _llm_type(self):
        return "esp-local-flan-t5"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        prompt = next(m.content for m in reversed(messages) if isinstance(m, HumanMessage))
        answer, inputs, outputs = _model(folder()).generate(prompt)
        usage = {"input_tokens": inputs, "output_tokens": outputs, "total_tokens": inputs + outputs}
        message = AIMessage(
            content=answer, usage_metadata=usage, response_metadata={"model_name": self.model_name}
        )
        return ChatResult(generations=[ChatGeneration(message=message)])
