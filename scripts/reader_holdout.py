"""Offline paired evaluation on Meridian FRESH. Run python -m scripts.reader_holdout."""
import hashlib
import json
from pathlib import Path

from apps.web import local_model
from esp.eval.corpus_tool import search
from esp.eval.fresh import FRESH
from esp.eval.tasks import TASKS, grade


def main():
    questions = {t.question.casefold().strip() for t in FRESH}
    if len(questions) != 40 or questions.intersection(t.question.casefold().strip() for t in TASKS):
        raise ValueError("Expected 40 distinct questions outside reader development")
    model = local_model._model(local_model.folder())
    rows = []
    for task in FRESH:
        q = task.question
        best = search(q, 1)
        names, linked = local_model.linked_context(q)
        context = "\n".join(d["content"] for d in best)
        for mode, docs, prompt in (
            ("best", [d["document"] for d in best], f"question: {q} context: {context}"),
            ("linked", names, linked),
        ):
            if not docs:
                raise ValueError(f"Missing context on {task.task_id}")
            reply, inputs, outputs = model.generate(prompt)
            rows.append(dict(task=task.task_id, question=q, mode=mode, documents=docs,
                             answer=reply, expected=task.answer, correct=grade(task, reply),
                             inputs=inputs, outputs=outputs))
    print(json.dumps(dict(suite="Meridian FRESH", revision=local_model.REVISION,
                          reader_sha256=hashlib.sha256(Path(local_model.__file__).read_bytes()).hexdigest(),
                          calls=len(rows), results=rows), indent=2))


if __name__ == "__main__":
    main()
